"""Predicciones y resultados diarios de producción de Apertura.

La serie ES=F emplea SPY como objetivo histórico para el rango y el resultado,
igual que el backtest: no hay aún suficiente historial intradía gratuito del ES.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import psycopg

from apertura.avisos import avisar_senal
from apertura.calendario_bursatil import (
    dia_de_mercado_anterior,
    es_dia_de_mercado,
    siguiente_dia_de_mercado,
    ventana,
)
from apertura.cierre import guardar_cierre
from apertura.config import url_base_datos
from apertura.db import conectar, mapa_series, registrar_ejecucion
from apertura.features.dataset import HORA_ES_PREMARKET, DatosHistoricos, construir_dataset
from apertura.modelo.backtest import (
    ParametrosModelo,
    ajustar_rango_cqr,
    cargar_datos_postgres,
    columnas_features,
    filas_entrenables,
)
from apertura.modelo.cierre import direccion_segura, prob_apertura
from apertura.modelo.rango import (
    MULTIPLICADOR_EVENTO,
    predecir_rango,
    preparar_historial,
)
from apertura.modelo.rango import ajustar as ajustar_rango_har
from apertura.simulacion import ejecutar_simulacion
from apertura.vencimiento import corregir_salto_de_contrato

REGISTRO = logging.getLogger(__name__)
ZONA_ET = ZoneInfo("America/New_York")
Momento = Literal["nocturna", "premarket"]
# Sesiones que se vuelven a calcular cada noche (una semana de mercado).
DIAS_REPASO = 5
SERIES = {"VOO": "voo", "ES=F": "es_proxy"}


def _selecciones(conn: psycopg.Connection) -> dict[str, dict[str, object]]:
    """Lee la última selección semanal o conserva el JSON como respaldo."""
    ruta = Path(__file__).with_name("modelo") / "seleccion.json"
    respaldo = json.loads(ruta.read_text(encoding="utf-8"))
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """select distinct on (clave) clave, datos
                   from public.seleccion_produccion
                   order by clave, calculada_en desc, id desc"""
            )
            filas = cursor.fetchall()
    except psycopg.errors.UndefinedTable:
        conn.rollback()
        REGISTRO.warning("No existe seleccion_produccion; se usa seleccion.json como respaldo")
        return respaldo
    selecciones = {
        str(clave): datos if isinstance(datos, dict) else json.loads(datos) for clave, datos in filas
    }
    faltantes = set(respaldo) - set(selecciones)
    if not filas or faltantes:
        razon = "está vacía" if not filas else f"no contiene: {', '.join(sorted(faltantes))}"
        REGISTRO.warning("seleccion_produccion %s; se usa seleccion.json como respaldo", razon)
        return respaldo
    return selecciones


def verificar_datos_frescos(datos: DatosHistoricos, momento: Momento, fecha: date) -> None:
    """Falla si faltan los datos del día: merge_asof usaría en silencio un valor viejo."""
    if momento == "premarket":
        es = datos.es_horario
        capturas = (
            pd.to_datetime(es["capturado_en"], utc=True).dt.tz_convert(ZONA_ET)
            if not es.empty
            else pd.Series(dtype="datetime64[ns, America/New_York]")
        )
        if not ((capturas.dt.date == fecha) & (capturas.dt.hour == HORA_ES_PREMARKET)).any():
            raise RuntimeError(
                f"Falta la barra de ES=F de las {HORA_ES_PREMARKET:02d}:00 ET del {fecha}: "
                "no se usa un dato viejo"
            )
    else:
        anterior = dia_de_mercado_anterior(fecha)
        voo = datos.precios.get("VOO", pd.DataFrame(columns=["fecha"]))
        fechas = set(pd.to_datetime(voo["fecha"]).dt.date)
        if anterior not in fechas:
            raise RuntimeError(f"Falta el cierre de VOO del {anterior}: la ingesta nocturna no se completó")


def regla_premarket(es_overnight: float) -> tuple[str, float, str]:
    """Sigue a los futuros ES (ADR-017) con una probabilidad según el tamaño del movimiento (ADR-030)."""
    if not np.isfinite(es_overnight):
        raise RuntimeError("Faltan datos de ES a las 09:00 o 16:00 ET para la predicción premarket")
    probabilidad = prob_apertura(es_overnight)
    certeza = max(probabilidad, 1 - probabilidad)
    confianza = "alta" if certeza >= 0.9 else "media" if certeza >= 0.75 else "baja"
    return direccion_segura(probabilidad), probabilidad, confianza


def regla_nocturna(acierto: float) -> tuple[str, float, str]:
    """Aplica la regla ADR-017: por la noche no hay señal direccional."""
    return "neutral", acierto, "baja"


def _modelo_existente(conn: psycopg.Connection, version: str) -> int | None:
    with conn.cursor() as cursor:
        cursor.execute("select id from public.modelo where version = %s", (version,))
        fila = cursor.fetchone()
    return int(fila[0]) if fila else None


def _ya_predicha(
    conn: psycopg.Connection, serie_id: int, fecha: date, momento: Momento, version: str
) -> bool:
    with conn.cursor() as cursor:
        cursor.execute(
            """select exists(
                select 1 from public.prediccion p join public.modelo m on m.id = p.modelo_id
                where p.serie_id = %s and p.fecha_objetivo = %s and p.momento = %s and m.version = %s
            )""",
            (serie_id, fecha, momento, version),
        )
        return bool(cursor.fetchone()[0])


def _upsert_modelo(
    conn: psycopg.Connection,
    serie_id: int,
    version: str,
    algoritmo: str,
    desde: date,
    hasta: date,
    acierto: float,
    regla: str,
    clave: str,
) -> int:
    parametros = json.dumps({"regla": regla, "cobertura_objetivo": 0.8, "clave_seleccion": clave})
    with conn.cursor() as cursor:
        cursor.execute(
            """insert into public.modelo
                (serie_id, version, algoritmo, entrenado_en, datos_desde, datos_hasta,
                 acierto_backtest, parametros, activo)
               values (%s, %s, %s, now(), %s, %s, %s, %s::jsonb, true)
               on conflict (version) do update set
                 serie_id = excluded.serie_id, algoritmo = excluded.algoritmo,
                 entrenado_en = excluded.entrenado_en, datos_desde = excluded.datos_desde,
                 datos_hasta = excluded.datos_hasta, acierto_backtest = excluded.acierto_backtest,
                 parametros = excluded.parametros, activo = true
               returning id""",
            (serie_id, version, algoritmo, desde, hasta, acierto, parametros),
        )
        modelo_id = int(cursor.fetchone()[0])
    conn.commit()
    return modelo_id


def _explicacion_premarket(overnight_pct: float, probabilidad: float) -> str:
    verbo = "suben" if overnight_pct > 0 else "bajan"
    inicio = f"Los futuros ES {verbo} {abs(overnight_pct):.2f} % desde el cierre de ayer. "
    if direccion_segura(probabilidad) == "neutral":
        return inicio + "Es un movimiento demasiado pequeño para saber hacia dónde abrirá."
    certeza = max(probabilidad, 1 - probabilidad)
    return inicio + (
        f"Con un movimiento de ese tamaño, la apertura va en esa dirección unas {certeza * 100:.0f} "
        "de cada 100 veces."
    )


def _explicacion_nocturna(acierto: float) -> str:
    return (
        "No hay una señal direccional nocturna fiable. "
        f"Históricamente hubo alza el {acierto:.0%} de las veces."
    )


def predecir(
    conn: psycopg.Connection,
    momento: Momento,
    fecha: date,
    serie: str,
    *,
    forzar: bool = False,
    datos: DatosHistoricos | None = None,
    parametros: ParametrosModelo | None = None,
) -> bool:
    """Calcula y guarda una predicción; devuelve falso cuando ya existía."""
    if serie not in SERIES:
        raise ValueError(f"Serie no admitida: {serie}")
    objetivo = SERIES[serie]
    clave = f"{objetivo}:{momento}"
    seleccion = _selecciones(conn)[clave]
    acierto = float(seleccion["acierto_linea_base"])
    regla = "futuros" if momento == "premarket" else "siempre_alza"
    prefijo = "futuros-cqr-v2" if momento == "premarket" else "siempre-alza-cqr-v1"
    version = f"{momento}-{prefijo}-{serie}"
    serie_id = mapa_series(conn).get(serie)
    if serie_id is None:
        raise RuntimeError(f"La serie {serie} no existe en la tabla serie")
    if not forzar and _ya_predicha(conn, serie_id, fecha, momento, version):
        REGISTRO.info("Ya existe la predicción %s %s %s", serie, fecha, momento)
        return False
    datos = datos or cargar_datos_postgres(url_base_datos())
    verificar_datos_frescos(datos, momento, fecha)
    dataset = construir_dataset(datos, momento, fecha_objetivo=fecha)
    fila = dataset.loc[dataset["fecha"] == pd.Timestamp(fecha)]
    if fila.empty:
        raise RuntimeError(f"No se pudo construir la fila objetivo para {fecha}")
    entrenamiento = filas_entrenables(dataset.loc[dataset["fecha"] < pd.Timestamp(fecha)], momento, objetivo)
    if len(entrenamiento) < 2:
        raise RuntimeError("No hay suficientes datos históricos para entrenar el rango")
    columnas = columnas_features(dataset)
    p10, p50, p90 = ajustar_rango_cqr(
        entrenamiento,
        fila,
        objetivo,
        columnas,
        parametros or ParametrosModelo(),
    )
    if momento == "premarket":
        overnight = float(fila.iloc[0].get("es_overnight", np.nan))
        direccion, probabilidad, confianza = regla_premarket(overnight)
        factores = {"es_overnight_pct": overnight * 100, "p50_pct": float(p50[0] * 100)}
        explicacion = _explicacion_premarket(overnight * 100, probabilidad)
        algoritmo = "Regla de futuros ES y rango cuantílico LightGBM calibrado con CQR"
    else:
        direccion, probabilidad, confianza = regla_nocturna(acierto)
        factores = {"p50_pct": float(p50[0] * 100)}
        explicacion = _explicacion_nocturna(acierto)
        algoritmo = "Regla sin señal direccional y rango cuantílico LightGBM calibrado con CQR"
    modelo_id = _upsert_modelo(
        conn,
        serie_id,
        version,
        algoritmo,
        pd.Timestamp(entrenamiento["fecha"].min()).date(),
        pd.Timestamp(entrenamiento["fecha"].max()).date(),
        acierto,
        regla,
        clave,
    )
    with conn.cursor() as cursor:
        cursor.execute(
            """insert into public.prediccion
                (modelo_id, serie_id, fecha_objetivo, momento, prob_alza, direccion, confianza,
                 variacion_esperada_pct, rango_bajo_pct, rango_alto_pct, factores, explicacion)
               values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s)
               on conflict (serie_id, fecha_objetivo, momento, modelo_id) do update set
                 generada_en = now(), prob_alza = excluded.prob_alza, direccion = excluded.direccion,
                 confianza = excluded.confianza, variacion_esperada_pct = excluded.variacion_esperada_pct,
                 rango_bajo_pct = excluded.rango_bajo_pct, rango_alto_pct = excluded.rango_alto_pct,
                 factores = excluded.factores, explicacion = excluded.explicacion""",
            (
                modelo_id,
                serie_id,
                fecha,
                momento,
                probabilidad,
                direccion,
                confianza,
                float(p50[0] * 100),
                float(p10[0] * 100),
                float(p90[0] * 100),
                json.dumps(factores),
                explicacion,
            ),
        )
    conn.commit()
    return True


def predecir_todas(
    conn: psycopg.Connection,
    momento: Momento,
    fecha: date,
    *,
    forzar: bool = False,
    parametros: ParametrosModelo | None = None,
) -> int:
    """Ejecuta y registra la predicción de ambos activos en un único ciclo."""
    tarea = f"prediccion-{momento}"
    with registrar_ejecucion(conn, tarea) as ejecucion:
        datos = cargar_datos_postgres(url_base_datos())
        if momento == "premarket":
            datos = corregir_salto_de_contrato(datos, fecha)
        ejecucion.registros = sum(
            predecir(conn, momento, fecha, serie, forzar=forzar, datos=datos, parametros=parametros)
            for serie in SERIES
        )
        try:
            _predecir_y_guardar_rango(conn, datos, momento, fecha)
        except Exception as error:  # El rango complementa la señal principal, no la interrumpe.
            conn.rollback()
            REGISTRO.warning("No se pudo calcular el rango de VOO para %s: %s", fecha, error)
        try:
            variacion = _variacion_es_premarket(datos, fecha) if momento == "premarket" else 0.0
            guardar_cierre(conn, fecha, momento, variacion)
        except Exception as error:
            conn.rollback()
            REGISTRO.warning("No se pudo calcular el cierre de VOO para %s: %s", fecha, error)
    return ejecucion.registros


def _variacion_es_premarket(datos: DatosHistoricos, fecha: date) -> float:
    """Variación entre el último cierre ES de 16:00 ET y la barra de 09:00 ET."""
    es = datos.es_horario.copy()
    if es.empty:
        raise RuntimeError("No hay capturas horarias de ES")
    es["capturado_en"] = pd.to_datetime(es["capturado_en"], utc=True).dt.tz_convert(ZONA_ET)
    es["precio"] = pd.to_numeric(es["precio"], errors="coerce")
    apertura = es.loc[
        (es["capturado_en"].dt.date == fecha) & (es["capturado_en"].dt.hour == HORA_ES_PREMARKET),
        "precio",
    ]
    cierres = es.loc[
        (es["capturado_en"] < datetime.combine(fecha, datetime.min.time(), ZONA_ET))
        & (es["capturado_en"].dt.hour == 16),
        "precio",
    ]
    if apertura.empty or cierres.empty or float(cierres.iloc[-1]) <= 0:
        raise RuntimeError("Faltan precios ES de las 09:00 o 16:00 ET para el rango")
    return float(apertura.iloc[-1] / cierres.iloc[-1] - 1)


def _evento_rango(conn: psycopg.Connection, fecha: date) -> tuple[str | None, float]:
    """Devuelve el evento de importancia 3 con mayor ajuste de volatilidad."""
    with conn.cursor() as cursor:
        cursor.execute(
            """select nombre, tipo from public.evento_economico
               where importancia = 3
                 and (fecha_hora at time zone 'America/New_York')::date = %s""",
            (fecha,),
        )
        eventos = cursor.fetchall()
    if not eventos:
        return None, 1.0
    nombre, tipo = max(eventos, key=lambda fila: MULTIPLICADOR_EVENTO.get(str(fila[1]).lower(), 1.0))
    return str(nombre), float(MULTIPLICADOR_EVENTO.get(str(tipo).lower(), 1.0))


def _predecir_y_guardar_rango(
    conn: psycopg.Connection, datos: DatosHistoricos, momento: Momento, fecha: date
) -> None:
    """Calcula y hace upsert del rango de VOO para la misma fecha de la señal."""
    voo = datos.precios.get("VOO", pd.DataFrame())
    vix = datos.precios.get("^VIX", pd.DataFrame())
    # Una predicción del día objetivo nunca usa su vela diaria, aunque por un reintento ya exista en BD.
    voo = voo.loc[pd.to_datetime(voo["fecha"]).dt.date < fecha].copy()
    vix = vix.loc[pd.to_datetime(vix["fecha"]).dt.date < fecha].copy()
    historial = preparar_historial(voo, vix)
    modelo = ajustar_rango_har(historial)
    ultima = historial.dropna(subset=["har1", "har5", "har22", "log_vix"]).iloc[-1]
    ultimo_cierre = float(pd.to_numeric(voo.sort_values("fecha").iloc[-1]["cierre"]))
    referencia = ultimo_cierre
    if momento == "premarket":
        referencia *= 1 + _variacion_es_premarket(datos, fecha)
    evento, multiplicador = _evento_rango(conn, fecha)
    prediccion = predecir_rango(modelo, ultima, referencia, multiplicador)
    serie_id = mapa_series(conn).get("VOO")
    if serie_id is None:
        raise RuntimeError("La serie VOO no existe en la tabla serie")
    with conn.cursor() as cursor:
        cursor.execute(
            """insert into public.prediccion_rango
                (serie_id, fecha_objetivo, momento, version, precio_referencia, rango_esperado_pct,
                 caida_p20_pct, subida_p80_pct, precio_compra, precio_bajo, precio_alto,
                 evento, multiplicador_evento)
               values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               on conflict (serie_id, fecha_objetivo, momento) do update set
                 generada_en = now(), version = excluded.version,
                 precio_referencia = excluded.precio_referencia,
                 rango_esperado_pct = excluded.rango_esperado_pct,
                 caida_p20_pct = excluded.caida_p20_pct, subida_p80_pct = excluded.subida_p80_pct,
                 precio_compra = excluded.precio_compra, precio_bajo = excluded.precio_bajo,
                 precio_alto = excluded.precio_alto, evento = excluded.evento,
                 multiplicador_evento = excluded.multiplicador_evento""",
            (
                serie_id,
                fecha,
                momento,
                prediccion["version"],
                prediccion["precio_referencia"],
                prediccion["rango_esperado_pct"],
                prediccion["caida_p20_pct"],
                prediccion["subida_p80_pct"],
                prediccion["precio_compra"],
                prediccion["precio_bajo"],
                prediccion["precio_alto"],
                evento,
                multiplicador,
            ),
        )
    conn.commit()


def resultado(conn: psycopg.Connection, fecha: date, serie: str) -> bool:
    """Recalcula el resultado en porcentaje para VOO o el proxy SPY de ES=F."""
    if serie not in SERIES:
        raise ValueError(f"Serie no admitida: {serie}")
    codigo_precio = "VOO" if serie == "VOO" else "SPY"
    ids = mapa_series(conn)
    serie_id = ids.get(serie)
    precio_id = ids.get(codigo_precio)
    if serie_id is None or precio_id is None:
        raise RuntimeError(f"Faltan las series necesarias para el resultado de {serie}")
    anterior = dia_de_mercado_anterior(fecha)
    with conn.cursor() as cursor:
        cursor.execute(
            """select fecha, apertura, cierre from public.precio_diario
               where serie_id = %s and fecha = any(%s)""",
            (precio_id, [anterior, fecha]),
        )
        precios = {fila[0]: fila[1:] for fila in cursor.fetchall()}
        if fecha not in precios or precios[fecha][0] is None:
            raise RuntimeError(f"Falta el precio de apertura de {codigo_precio} para {fecha}")
        if anterior not in precios or precios[anterior][1] is None:
            raise RuntimeError(f"Falta el cierre anterior de {codigo_precio} para {anterior}")
        cursor.execute(
            "select coalesce(sum(monto), 0) from public.dividendo where serie_id = %s and fecha = %s",
            (precio_id, fecha),
        )
        dividendo = float(cursor.fetchone()[0])
        apertura, cierre_anterior = map(float, (precios[fecha][0], precios[anterior][1]))
        variacion = ((apertura + dividendo) / cierre_anterior - 1) * 100
        cursor.execute(
            """select rango_bajo_pct, rango_alto_pct from public.prediccion
               where serie_id = %s and fecha_objetivo = %s
               order by case momento when 'premarket' then 0 else 1 end limit 1""",
            (serie_id, fecha),
        )
        rango = cursor.fetchone()
        dentro = None if rango is None or None in rango else float(rango[0]) <= variacion <= float(rango[1])
        cursor.execute(
            """insert into public.resultado
                (fecha, serie_id, cierre_anterior, apertura, variacion_pct, direccion_real, dentro_rango)
               values (%s, %s, %s, %s, %s, %s, %s)
               on conflict (serie_id, fecha) do update set cierre_anterior = excluded.cierre_anterior,
                 apertura = excluded.apertura, variacion_pct = excluded.variacion_pct,
                 direccion_real = excluded.direccion_real, dentro_rango = excluded.dentro_rango""",
            (
                fecha,
                serie_id,
                cierre_anterior,
                apertura,
                variacion,
                "alza" if variacion > 0 else "baja",
                dentro,
            ),
        )
    conn.commit()
    return True


def recalcular_resultados(conn: psycopg.Connection, fecha: date) -> int:
    """Registra el resultado de ambas series para una fecha de mercado."""
    with registrar_ejecucion(conn, "resultado") as ejecucion:
        ejecucion.registros = sum(resultado(conn, fecha, serie) for serie in SERIES)
    return ejecucion.registros


def ponerse_al_dia(conn: psycopg.Connection, hoy: date, dias: int = DIAS_REPASO) -> int:
    """Repasa las últimas sesiones: completa las que faltan y corrige dividendos que llegaron tarde.

    Un día antiguo que no se pueda calcular solo se registra; el de ``hoy`` sí es obligatorio.
    """
    sesiones = [hoy]
    while len(sesiones) < dias:
        sesiones.append(dia_de_mercado_anterior(sesiones[-1]))
    total = 0
    for fecha in reversed(sesiones):
        try:
            total += recalcular_resultados(conn, fecha)
            ejecutar_simulacion(conn, fecha)
        except Exception as error:
            if fecha == hoy:
                raise
            conn.rollback()
            REGISTRO.warning("No se pudo repasar el resultado del %s: %s", fecha, error)
    return total


def _fecha_argumento(valor: str) -> date:
    try:
        return date.fromisoformat(valor)
    except ValueError as error:
        raise argparse.ArgumentTypeError("La fecha debe tener formato YYYY-MM-DD") from error


def _ahora(valor: str | None) -> datetime:
    if valor is None:
        return datetime.now(UTC)
    try:
        resultado = datetime.fromisoformat(valor.replace("Z", "+00:00"))
    except ValueError as error:
        raise argparse.ArgumentTypeError("--ahora debe ser una fecha ISO con zona horaria") from error
    if resultado.tzinfo is None:
        raise argparse.ArgumentTypeError("--ahora debe incluir zona horaria")
    return resultado


def crear_parser() -> argparse.ArgumentParser:
    """Crea la interfaz de línea de comandos de producción."""
    parser = argparse.ArgumentParser(description="Predicciones diarias de Apertura")
    sub = parser.add_subparsers(dest="comando", required=True)
    ventana_parser = sub.add_parser("ventana")
    ventana_parser.add_argument("tarea", choices=["manana", "noche"])
    ventana_parser.add_argument("--ahora")
    for nombre in ("manana", "noche"):
        comando = sub.add_parser(nombre)
        comando.add_argument("--ahora")
        comando.add_argument("--forzar", action="store_true")
    resultado_parser = sub.add_parser("resultado")
    resultado_parser.add_argument("--fecha", required=True, type=_fecha_argumento)
    simulacion_parser = sub.add_parser("simular")
    simulacion_parser.add_argument("--fecha", required=True, type=_fecha_argumento)
    predecir_parser = sub.add_parser("predecir")
    predecir_parser.add_argument("--momento", required=True, choices=["nocturna", "premarket"])
    predecir_parser.add_argument("--fecha", required=True, type=_fecha_argumento)
    predecir_parser.add_argument("--forzar", action="store_true")
    return parser


def _escribir_salida_gha(ejecutar: bool) -> None:
    salida = os.getenv("GITHUB_OUTPUT")
    if salida:
        with Path(salida).open("a", encoding="utf-8") as archivo:
            archivo.write(f"ejecutar={'true' if ejecutar else 'false'}\n")


def main(argv: list[str] | None = None) -> int:
    """Ejecuta los comandos de producción y devuelve cero fuera de ventana."""
    argumentos = crear_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        ahora = _ahora(getattr(argumentos, "ahora", None))
        if argumentos.comando == "ventana":
            ejecutar = ventana(argumentos.tarea, ahora)
            print("si" if ejecutar else "no")
            _escribir_salida_gha(ejecutar)
            return 0
        hoy = ahora.astimezone(ZONA_ET).date()
        if (
            argumentos.comando in {"manana", "noche"}
            and not argumentos.forzar
            and not ventana(argumentos.comando, ahora)
        ):
            REGISTRO.info("Fuera de la ventana de %s; no se ejecuta", argumentos.comando)
            return 0
        with conectar() as conn:
            if argumentos.comando == "manana":
                predecir_todas(conn, "premarket", hoy, forzar=argumentos.forzar)
                try:
                    avisar_senal(conn)
                except Exception as error:
                    REGISTRO.warning("No se pudo enviar el aviso premarket: %s", error)
            elif argumentos.comando == "noche":
                if es_dia_de_mercado(hoy):
                    ponerse_al_dia(conn, hoy)
                predecir_todas(conn, "nocturna", siguiente_dia_de_mercado(hoy), forzar=argumentos.forzar)
            elif argumentos.comando == "resultado":
                recalcular_resultados(conn, argumentos.fecha)
            elif argumentos.comando == "simular":
                ejecutar_simulacion(conn, argumentos.fecha)
            else:
                predecir_todas(conn, argumentos.momento, argumentos.fecha, forzar=argumentos.forzar)
    except Exception as error:
        REGISTRO.error("La producción falló: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
