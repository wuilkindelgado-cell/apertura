"""Revisión intradía de alertas de precio de VOO."""

from __future__ import annotations

import argparse
import logging
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf
from pywebpush import webpush

from apertura.avisos import enviar
from apertura.calendario_bursatil import es_dia_de_mercado
from apertura.cierre import actualizar_en_sesion
from apertura.db import conectar, insertar_precio_puntual, mapa_series, registrar_ejecucion
from apertura.fuentes.mercados import ultimo_cierre_valido

REGISTRO = logging.getLogger(__name__)
ZONA_ET = ZoneInfo("America/New_York")


def mercado_abierto(ahora: datetime) -> bool:
    """Indica si la sesión regular de la NYSE está abierta en ``ahora``."""
    if ahora.tzinfo is None:
        raise ValueError("ahora debe incluir zona horaria")
    ahora_et = ahora.astimezone(ZONA_ET)
    return es_dia_de_mercado(ahora_et.date()) and time(9, 30) <= ahora_et.time() < time(16)


def precio_actual_voo() -> tuple[float, datetime]:
    """Descarga el último cierre válido y la hora de su barra de un minuto."""
    try:
        datos = yf.download(
            "VOO",
            period="1d",
            interval="1m",
            auto_adjust=False,
            progress=False,
            threads=False,
        )
    except Exception as error:
        raise RuntimeError("No se pudo descargar el precio actual de VOO") from error
    precio = ultimo_cierre_valido(datos, "VOO")
    if precio is None:
        raise RuntimeError("No hay un precio actual válido de VOO")
    cierre = datos["Close"]
    if isinstance(cierre, pd.DataFrame):
        cierre = cierre["VOO"] if "VOO" in cierre.columns else cierre.iloc[:, 0]
    validos = pd.to_numeric(cierre, errors="coerce").dropna()
    validos = validos[validos > 0]
    if validos.empty:
        raise RuntimeError("No hay una barra de un minuto válida de VOO")
    capturado_en = pd.Timestamp(validos.index[-1])
    if capturado_en.tzinfo is None:
        capturado_en = capturado_en.tz_localize(UTC)
    else:
        capturado_en = capturado_en.tz_convert(UTC)
    return precio, capturado_en.to_pydatetime()


def guardar_precio_actual(conn, precio: float, capturado_en: datetime) -> bool:
    """Guarda la captura de VOO sin impedir que las alertas sigan si falla."""
    try:
        serie_id = mapa_series(conn).get("VOO")
        if serie_id is None:
            REGISTRO.warning("No se guardó el precio puntual: no existe la serie VOO")
            return False
        insertar_precio_puntual(conn, serie_id, capturado_en, precio)
    except Exception:
        # Un error de escritura deja la transacción de psycopg abortada; la alerta aún debe poder leerse.
        try:
            conn.rollback()
        except Exception:
            pass
        REGISTRO.warning("No se pudo guardar el precio puntual de VOO", exc_info=True)
        return False
    return True


def _ya_disparo_hoy(ultima_vez: datetime | None, hoy: date) -> bool:
    if ultima_vez is None:
        return False
    if ultima_vez.tzinfo is None:
        ultima_vez = ultima_vez.replace(tzinfo=UTC)
    return ultima_vez.astimezone(ZONA_ET).date() == hoy


def _precio_compra_hoy(conn, hoy: date) -> float | None:
    with conn.cursor() as cursor:
        cursor.execute(
            """select r.precio_compra
               from public.prediccion_rango r
               join public.serie s on s.id = r.serie_id
               where s.codigo = 'VOO' and r.fecha_objetivo = %s
                 and r.momento in ('premarket', 'nocturna')
               order by (r.momento = 'premarket') desc, r.generada_en desc, r.id desc
               limit 1""",
            (hoy,),
        )
        fila = cursor.fetchone()
    return float(fila[0]) if fila is not None else None


def revisar_alertas(
    conn,
    precio: float,
    cierre_anterior: float | None,
    precio_compra_hoy: float | None,
    ahora: datetime,
    enviar_fn=webpush,
) -> int:
    """Envía y marca las alertas que se cumplen; una segunda corrida no las repite."""
    if ahora.tzinfo is None:
        raise ValueError("ahora debe incluir zona horaria")
    hoy = ahora.astimezone(ZONA_ET).date()
    with conn.cursor() as cursor:
        cursor.execute(
            """select a.id, a.tipo, a.umbral, a.ultima_vez, d.endpoint
               from public.alerta_precio a
               join public.dispositivo_push d on d.id = a.dispositivo_id
               where a.activa
               order by a.id
               for update of a"""
        )
        alertas = cursor.fetchall()

    disparadas = 0
    for alerta_id, tipo, umbral, ultima_vez, endpoint in alertas:
        umbral_float = float(umbral) if umbral is not None else None
        desactivar = False
        titulo: str | None = None
        if tipo == "bajo" and precio <= umbral_float:
            titulo = f"VOO bajó a ${precio:.2f}"
            desactivar = True
        elif tipo == "alto" and precio >= umbral_float:
            titulo = f"VOO subió a ${precio:.2f}"
            desactivar = True
        elif tipo == "compra" and precio_compra_hoy is not None and precio <= precio_compra_hoy:
            if not _ya_disparo_hoy(ultima_vez, hoy):
                titulo = f"VOO llegó al precio para comprar barato (${precio:.2f})"
        elif tipo == "movimiento" and cierre_anterior is not None and cierre_anterior > 0:
            variacion = (precio / cierre_anterior - 1) * 100
            if abs(variacion) >= umbral_float and not _ya_disparo_hoy(ultima_vez, hoy):
                titulo = f"VOO se mueve {variacion:+.2f} % hoy"
        if titulo is None:
            continue

        enviados = enviar(
            conn,
            "alerta-precio",
            titulo,
            "Se revisa cada 10 minutos con la bolsa abierta.",
            "/",
            enviar_fn=enviar_fn,
            endpoint=endpoint,
        )
        if not enviados:
            continue
        with conn.cursor() as cursor:
            cursor.execute(
                """update public.alerta_precio
                   set activa = case when %s then false else activa end,
                       ultima_vez = now()
                   where id = %s""",
                (desactivar, alerta_id),
            )
        conn.commit()
        disparadas += 1
    return disparadas


def _cierre_anterior(conn, hoy: date) -> float | None:
    with conn.cursor() as cursor:
        cursor.execute(
            """select p.cierre
               from public.precio_diario p join public.serie s on s.id = p.serie_id
               where s.codigo = 'VOO' and p.fecha < %s
               order by p.fecha desc limit 1""",
            (hoy,),
        )
        fila = cursor.fetchone()
    return float(fila[0]) if fila is not None else None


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
    parser = argparse.ArgumentParser(description="Alertas de precio de VOO")
    subcomandos = parser.add_subparsers(dest="comando", required=True)
    revisar = subcomandos.add_parser("revisar")
    revisar.add_argument("--ahora")
    revisar.add_argument("--forzar", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    argumentos = crear_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        ahora = _ahora(argumentos.ahora)
        if not argumentos.forzar and not mercado_abierto(ahora):
            REGISTRO.info("La bolsa está cerrada; no se revisan alertas")
            return 0
        hoy = ahora.astimezone(ZONA_ET).date()
        with conectar() as conn, registrar_ejecucion(conn, "alertas") as ejecucion:
            precio, capturado_en = precio_actual_voo()
            guardar_precio_actual(conn, precio, capturado_en)
            # Con --forzar fuera de horario, el precio no es de la sesión en curso.
            if mercado_abierto(capturado_en):
                actualizar_en_sesion(conn, precio, capturado_en)
            ejecucion.registros = revisar_alertas(
                conn, precio, _cierre_anterior(conn, hoy), _precio_compra_hoy(conn, hoy), ahora
            )
    except Exception as error:
        REGISTRO.error("La revisión de alertas falló: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
