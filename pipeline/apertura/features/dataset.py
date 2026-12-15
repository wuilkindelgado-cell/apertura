"""Dataset temporal de Apertura, con disponibilidad explícita de cada observación.

La regla importante de este módulo es sencilla: una fila no se junta por su
fecha sino por ``disponible_en`` y con ``merge_asof(..., direction='backward')``.
Así un festivo o una publicación retrasada conserva el último dato que ya era
conocido, y nunca uno publicado después del corte.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import time
from typing import Literal
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ZONA_ET = ZoneInfo("America/New_York")
Momento = Literal["nocturna", "premarket"]
CODIGOS_CIERRE_1715 = ("ES=F", "NQ=F", "CL=F", "GC=F", "DX-Y.NYB")
CODIGOS_ASIA = ("^N225", "^HSI")
CODIGOS_EUROPA = ("^STOXX50E", "^GDAXI")
FRED_DIARIOS = ("DGS2", "DGS10", "T10Y2Y", "BAA10Y")


@dataclass
class DatosHistoricos:
    """Tablas normalizadas leídas de Postgres, independientes de la conexión."""

    precios: dict[str, pd.DataFrame] = field(default_factory=dict)
    observaciones: dict[str, pd.DataFrame] = field(default_factory=dict)
    subastas: pd.DataFrame = field(default_factory=pd.DataFrame)
    es_horario: pd.DataFrame = field(default_factory=pd.DataFrame)
    dividendos: dict[str, pd.DataFrame] = field(default_factory=dict)


# ADR-027: el premarket usa el precio de ES de las 09:00 ET (93,5 % de acierto frente a 87 % a las 08:00).
HORA_ES_PREMARKET = 9
HORA_CORTE_PREMARKET = time(9, 15)


def _fecha(valor: object) -> pd.Timestamp:
    return pd.Timestamp(valor).normalize()


def _instante(fecha: object, hora: time) -> pd.Timestamp:
    return pd.Timestamp(fecha).normalize().tz_localize(ZONA_ET) + pd.Timedelta(
        hours=hora.hour, minutes=hora.minute
    )


def _serie_precios(datos: DatosHistoricos, codigo: str) -> pd.DataFrame:
    """Devuelve una serie diaria con tipos predecibles, incluso si falta."""
    base = datos.precios.get(codigo, pd.DataFrame()).copy()
    columnas = ["fecha", "apertura", "maximo", "minimo", "cierre", "volumen"]
    if base.empty:
        return pd.DataFrame(columns=columnas)
    for columna in columnas:
        if columna not in base:
            base[columna] = np.nan
    base["fecha"] = pd.to_datetime(base["fecha"]).dt.normalize()
    for columna in columnas[1:]:
        base[columna] = pd.to_numeric(base[columna], errors="coerce")
    return base[columnas].drop_duplicates("fecha", keep="last").sort_values("fecha").reset_index(drop=True)


def _con_disponibilidad_precios(precios: pd.DataFrame, codigo: str) -> pd.DataFrame:
    """Añade instantes de disponibilidad de apertura y cierre a precios diarios."""
    salida = precios.copy()
    if salida.empty:
        salida["disponible_apertura"] = pd.Series(dtype="datetime64[ns, America/New_York]")
        salida["disponible_cierre"] = pd.Series(dtype="datetime64[ns, America/New_York]")
        return salida
    if codigo in {"VOO", "SPY", "^VIX"}:
        hora_cierre, hora_apertura = time(16, 15), time(9, 35)
    elif codigo in CODIGOS_CIERRE_1715:
        hora_cierre, hora_apertura = time(17, 15), time(17, 15)
    elif codigo in CODIGOS_ASIA:
        hora_cierre, hora_apertura = time(4, 30), time(4, 30)
    elif codigo in CODIGOS_EUROPA:
        hora_cierre, hora_apertura = time(12), time(3, 30)
    else:
        hora_cierre, hora_apertura = time(16, 15), time(9, 35)
    salida["disponible_apertura"] = [_instante(fecha, hora_apertura) for fecha in salida["fecha"]]
    salida["disponible_cierre"] = [_instante(fecha, hora_cierre) for fecha in salida["fecha"]]
    return salida


def _con_disponibilidad_fred(observaciones: pd.DataFrame, codigo: str) -> pd.DataFrame:
    """Modela el retraso conservador de dos días hábiles de las series FRED."""
    salida = observaciones.copy()
    if salida.empty:
        return pd.DataFrame(columns=["fecha", "valor", "disponible_en"])
    salida["fecha"] = pd.to_datetime(salida["fecha"]).dt.normalize()
    salida["valor"] = pd.to_numeric(salida["valor"], errors="coerce")
    if codigo == "WALCL":
        # WALCL está fechado el miércoles; se publica el viernes posterior.
        dias_hasta_viernes = (4 - salida["fecha"].dt.day_of_week) % 7
        salida["disponible_en"] = [
            _instante(fecha + pd.Timedelta(days=int(dias)), time())
            for fecha, dias in zip(salida["fecha"], dias_hasta_viernes, strict=True)
        ]
    else:
        salida["disponible_en"] = [_instante(fecha + pd.offsets.BDay(2), time()) for fecha in salida["fecha"]]
    return salida[["fecha", "valor", "disponible_en"]].sort_values("fecha").reset_index(drop=True)


def normalizar_plazo_anios(plazo: object) -> int | None:
    """Normaliza ``9-Year 11-Month`` a 10 y otros plazos al año más cercano."""
    if plazo is None or pd.isna(plazo):
        return None
    texto = str(plazo).casefold()
    anos = re.search(r"(\d+)\s*[- ]?year", texto)
    meses = re.search(r"(\d+)\s*[- ]?month", texto)
    if not anos and not meses:
        return None
    total_meses = (int(anos.group(1)) if anos else 0) * 12 + (int(meses.group(1)) if meses else 0)
    return int(np.floor(total_meses / 12 + 0.5))


def _caracteristica(nombre: str, valores: pd.Series, disponible: pd.Series) -> pd.DataFrame:
    salida = pd.DataFrame({"disponible_en": disponible, nombre: valores})
    return salida.dropna(subset=["disponible_en"]).sort_values("disponible_en").reset_index(drop=True)


def _caracteristicas_cierre(datos: DatosHistoricos, codigo: str, prefijo: str) -> list[pd.DataFrame]:
    precios = _con_disponibilidad_precios(_serie_precios(datos, codigo), codigo)
    if precios.empty:
        return []
    cierre = precios["cierre"]
    disponible = precios["disponible_cierre"]
    return [_caracteristica(f"retorno_1d_{prefijo}", cierre.pct_change(), disponible)]


def _fuentes_caracteristicas(datos: DatosHistoricos, momento: Momento) -> list[pd.DataFrame]:
    """Precalcula valores y la hora exacta desde la que pueden emplearse."""
    fuentes: list[pd.DataFrame] = []
    voo = _con_disponibilidad_precios(_serie_precios(datos, "VOO"), "VOO")
    if not voo.empty:
        cierre = voo["cierre"]
        fuentes.extend(
            [
                _caracteristica("retorno_1d_voo", cierre.pct_change(), voo["disponible_cierre"]),
                _caracteristica("retorno_5d_voo", cierre.pct_change(5), voo["disponible_cierre"]),
                _caracteristica("retorno_20d_voo", cierre.pct_change(20), voo["disponible_cierre"]),
                _caracteristica(
                    "volatilidad_20d_voo", cierre.pct_change().rolling(20).std(), voo["disponible_cierre"]
                ),
                _caracteristica(
                    "gap_ultimo_voo", voo["apertura"] / cierre.shift(1) - 1, voo["disponible_cierre"]
                ),
                _caracteristica(
                    "retorno_intradia_ultimo_voo", cierre / voo["apertura"] - 1, voo["disponible_cierre"]
                ),
            ]
        )
    vix = _con_disponibilidad_precios(_serie_precios(datos, "^VIX"), "^VIX")
    if not vix.empty:
        fuentes.extend(
            [
                _caracteristica("nivel_vix", vix["cierre"], vix["disponible_cierre"]),
                _caracteristica("cambio_1d_vix", vix["cierre"].pct_change(), vix["disponible_cierre"]),
            ]
        )
    for codigo, prefijo in ((x, x.lower().replace("^", "").replace("=", "")) for x in CODIGOS_CIERRE_1715):
        fuentes.extend(_caracteristicas_cierre(datos, codigo, prefijo))
    for codigo, prefijo in ((x, x.lower().replace("^", "")) for x in (*CODIGOS_ASIA, *CODIGOS_EUROPA)):
        fuentes.extend(_caracteristicas_cierre(datos, codigo, prefijo))

    for codigo in (*FRED_DIARIOS, "WALCL"):
        original = datos.observaciones.get(codigo, pd.DataFrame())
        serie = _con_disponibilidad_fred(original, codigo)
        if serie.empty:
            continue
        valor, disponible = serie["valor"], serie["disponible_en"]
        if codigo == "DGS10":
            fuentes.extend(
                [
                    _caracteristica("nivel_dgs10", valor, disponible),
                    _caracteristica("cambio_5d_dgs10", valor.diff(5), disponible),
                ]
            )
        elif codigo == "DGS2":
            fuentes.append(_caracteristica("cambio_5d_dgs2", valor.diff(5), disponible))
        elif codigo == "T10Y2Y":
            fuentes.append(_caracteristica("nivel_t10y2y", valor, disponible))
        elif codigo == "BAA10Y":
            fuentes.extend(
                [
                    _caracteristica("nivel_baa10y", valor, disponible),
                    _caracteristica("cambio_5d_baa10y", valor.diff(5), disponible),
                ]
            )
        else:
            fuentes.append(_caracteristica("cambio_4s_walcl", valor.pct_change(4), disponible))

    fuentes.extend(_caracteristicas_subastas(datos))
    if momento == "premarket":
        fuentes.extend(_caracteristicas_premarket(datos))
    return fuentes


def _caracteristicas_subastas(datos: DatosHistoricos) -> list[pd.DataFrame]:
    subastas = datos.subastas.copy()
    requeridas = {"fecha", "tipo", "plazo", "bid_to_cover", "pct_indirectos"}
    if subastas.empty or not requeridas.issubset(subastas.columns):
        return []
    subastas["fecha"] = pd.to_datetime(subastas["fecha"]).dt.normalize()
    subastas["anios"] = subastas["plazo"].map(normalizar_plazo_anios)
    subastas["disponible_en"] = [_instante(fecha, time(13, 30)) for fecha in subastas["fecha"]]
    salida: list[pd.DataFrame] = []
    for anos in (10, 30):
        parte = subastas.loc[
            (subastas["anios"] == anos) & subastas["tipo"].isin(["note", "bond"])
        ].sort_values("disponible_en")
        if parte.empty:
            continue
        for campo, nombre in (("bid_to_cover", "bid_to_cover"), ("pct_indirectos", "pct_indirectos")):
            valores = pd.to_numeric(parte[campo], errors="coerce")
            delta = valores - valores.rolling(12, min_periods=12).mean().shift(1)
            salida.append(_caracteristica(f"subasta_{anos}a_{nombre}_vs12", delta, parte["disponible_en"]))
    return salida


def _caracteristicas_premarket(datos: DatosHistoricos) -> list[pd.DataFrame]:
    salida: list[pd.DataFrame] = []
    for codigo, prefijo in (("^N225", "n225"), ("^HSI", "hsi")):
        precios = _con_disponibilidad_precios(_serie_precios(datos, codigo), codigo)
        if not precios.empty:
            salida.append(
                _caracteristica(
                    f"retorno_dia_t_{prefijo}", precios["cierre"].pct_change(), precios["disponible_cierre"]
                )
            )
    for codigo, prefijo in (("^STOXX50E", "stoxx50e"), ("^GDAXI", "gdaxi")):
        precios = _con_disponibilidad_precios(_serie_precios(datos, codigo), codigo)
        if not precios.empty:
            salida.append(
                _caracteristica(
                    f"apertura_dia_t_{prefijo}",
                    precios["apertura"] / precios["cierre"].shift(1) - 1,
                    precios["disponible_apertura"],
                )
            )
    es = datos.es_horario.copy()
    if not es.empty and {"capturado_en", "precio"}.issubset(es.columns):
        es["capturado_en"] = pd.to_datetime(es["capturado_en"], utc=True).dt.tz_convert(ZONA_ET)
        es["precio"] = pd.to_numeric(es["precio"], errors="coerce")
        es["fecha"] = es["capturado_en"].dt.normalize()
        es["hora"] = es["capturado_en"].dt.hour
        ocho = es.loc[es["hora"] == HORA_ES_PREMARKET, ["fecha", "precio", "capturado_en"]].rename(
            columns={"precio": "p8"}
        )
        # Precio de las 16:00 ET del día de mercado anterior: última barra de las 16:00 previa a la de 09:00
        # (con merge_asof, los lunes toman la del viernes).
        cierre = es.loc[es["hora"] == 16, ["capturado_en", "precio"]].rename(
            columns={"capturado_en": "instante_16", "precio": "p16_anterior"}
        )
        combinado = pd.merge_asof(
            ocho.sort_values("capturado_en"),
            cierre.sort_values("instante_16"),
            left_on="capturado_en",
            right_on="instante_16",
            direction="backward",
            allow_exact_matches=False,
        )
        # Se guarda el Open de cada barra: el precio de las 09:00 se conoce a las 09:00 (+1 min de margen).
        salida.append(
            _caracteristica(
                "es_overnight",
                combinado["p8"] / combinado["p16_anterior"] - 1,
                combinado["capturado_en"] + pd.Timedelta(minutes=1),
            )
        )
    return salida


def _unir_asof(cortes: pd.DataFrame, fuentes: list[pd.DataFrame]) -> pd.DataFrame:
    """Une cada fuente al último valor publicado antes de cada instante de corte."""
    resultado = cortes.sort_values("corte").reset_index(drop=True).copy()
    for fuente in fuentes:
        columnas = [c for c in fuente.columns if c != "disponible_en"]
        if not columnas:
            continue
        derecha = (
            fuente[["disponible_en", *columnas]].dropna(subset=["disponible_en"]).sort_values("disponible_en")
        )
        resultado = pd.merge_asof(
            resultado,
            derecha,
            left_on="corte",
            right_on="disponible_en",
            direction="backward",
        ).drop(columns="disponible_en")
    return resultado


def _objetivo(datos: DatosHistoricos, codigo: str) -> pd.DataFrame:
    precios = _serie_precios(datos, codigo)
    if precios.empty:
        return pd.DataFrame(columns=["fecha", "gap_pct", "y"])
    dividendos = datos.dividendos.get(codigo, pd.DataFrame()).copy()
    if dividendos.empty:
        dividendos = pd.DataFrame(columns=["fecha", "monto"])
    else:
        dividendos["fecha"] = pd.to_datetime(dividendos["fecha"]).dt.normalize()
        dividendos["monto"] = pd.to_numeric(dividendos["monto"], errors="coerce")
        dividendos = dividendos.groupby("fecha", as_index=False)["monto"].sum()
    salida = precios.merge(dividendos, on="fecha", how="left")
    salida["monto"] = salida["monto"].fillna(0.0)
    salida["gap_pct"] = (salida["apertura"] + salida["monto"]) / salida["cierre"].shift(1) - 1
    salida["y"] = (salida["gap_pct"] > 0).astype("Int64")
    salida.loc[salida["gap_pct"].isna(), "y"] = pd.NA
    return salida[["fecha", "gap_pct", "y"]]


def construir_dataset(
    datos: DatosHistoricos,
    momento: Momento,
    solo_fechas: list[object] | None = None,
    fecha_objetivo: object | None = None,
) -> pd.DataFrame:
    """Construye el dataset del momento sin consultar ningún valor futuro."""
    base = _objetivo(datos, "VOO").rename(columns={"gap_pct": "gap_pct_voo", "y": "y_voo"})
    spy = _objetivo(datos, "SPY").rename(columns={"gap_pct": "gap_pct_es_proxy", "y": "y_es_proxy"})
    base = base.merge(spy, on="fecha", how="left")
    if fecha_objetivo is not None:
        fecha = _fecha(fecha_objetivo)
        if fecha not in set(base["fecha"]):
            # La fila artificial debe existir antes de calcular el día anterior y
            # los cortes: así la nocturna usa el último cierre real disponible.
            base = pd.concat(
                [
                    base,
                    pd.DataFrame(
                        {
                            "fecha": [fecha],
                            "gap_pct_voo": [np.nan],
                            "y_voo": pd.Series([pd.NA], dtype="Int64"),
                            "gap_pct_es_proxy": [np.nan],
                            "y_es_proxy": pd.Series([pd.NA], dtype="Int64"),
                        }
                    ),
                ],
                ignore_index=True,
            ).sort_values("fecha", ignore_index=True)
    if base.empty:
        return base
    anterior = base["fecha"].shift(1)
    if momento == "nocturna":
        cortes = [
            _instante(fecha if pd.notna(fecha) else objetivo - pd.Timedelta(days=1), time(16, 30))
            for objetivo, fecha in zip(base["fecha"], anterior, strict=True)
        ]
    elif momento == "premarket":
        cortes = [_instante(fecha, HORA_CORTE_PREMARKET) for fecha in base["fecha"]]
    else:
        raise ValueError(f"Momento no admitido: {momento}")
    base["corte"] = cortes
    base["dias_desde_ultimo_mercado"] = (base["fecha"] - anterior).dt.days
    base["dia_semana"] = base["fecha"].dt.day_of_week
    base["baseline_ayer"] = base["y_voo"].shift(1)
    if solo_fechas is not None:
        fechas = pd.DatetimeIndex(pd.to_datetime(solo_fechas)).normalize()
        base = base.loc[base["fecha"].isin(fechas)].copy()
    resultado = _unir_asof(base, _fuentes_caracteristicas(datos, momento))
    resultado["baseline_siempre_alza"] = 1
    if "es_overnight" in resultado:
        resultado["baseline_futuros"] = (
            resultado["es_overnight"].gt(0).astype("Float64").where(resultado["es_overnight"].notna())
        )
    else:
        resultado["baseline_futuros"] = pd.Series(pd.NA, index=resultado.index, dtype="Float64")
    return resultado.sort_values("fecha").reset_index(drop=True)


def verificar_sin_futuro(
    datos: DatosHistoricos,
    momento: Momento,
    fechas: list[object],
    columnas: list[str] | None = None,
    constructor: Callable[[DatosHistoricos, Momento], pd.DataFrame] = construir_dataset,
) -> bool:
    """Comprueba por recomputación que eliminar lo posterior a cada corte no cambia features.

    Es una prueba ejecutable del contrato anti-futuro. Los objetivos se excluyen
    porque, por definición, se conocen después de la predicción.
    """
    if constructor is construir_dataset:
        completo = construir_dataset(datos, momento, fechas).set_index("fecha")
    else:
        completo = constructor(datos, momento).set_index("fecha")
    columnas = columnas or [
        c for c in completo if c not in {"gap_pct_voo", "y_voo", "gap_pct_es_proxy", "y_es_proxy", "corte"}
    ]
    for fecha in fechas:
        fecha_ts = _fecha(fecha)
        corte = completo.loc[fecha_ts, "corte"]
        filtrado = _filtrar_hasta(datos, corte)
        if constructor is construir_dataset:
            parcial = construir_dataset(filtrado, momento, [fecha_ts]).set_index("fecha")
        else:
            parcial = constructor(filtrado, momento).set_index("fecha")
        izquierda = completo.loc[fecha_ts, columnas]
        derecha = parcial.loc[fecha_ts].reindex(columnas)
        if not np.allclose(
            pd.to_numeric(izquierda, errors="coerce"), pd.to_numeric(derecha, errors="coerce"), equal_nan=True
        ):
            return False
    return True


def _filtrar_hasta(datos: DatosHistoricos, corte: pd.Timestamp) -> DatosHistoricos:
    """Oculta campos individuales aún no publicados, para la auditoría anti-futuro."""
    precios: dict[str, pd.DataFrame] = {}
    for codigo, _bruto in datos.precios.items():
        tabla = _con_disponibilidad_precios(_serie_precios(datos, codigo), codigo)
        tabla.loc[tabla["disponible_cierre"] > corte, ["cierre", "maximo", "minimo", "volumen"]] = np.nan
        tabla.loc[tabla["disponible_apertura"] > corte, "apertura"] = np.nan
        precios[codigo] = tabla.drop(columns=["disponible_cierre", "disponible_apertura"])
    observaciones: dict[str, pd.DataFrame] = {}
    for codigo, bruto in datos.observaciones.items():
        tabla = _con_disponibilidad_fred(bruto, codigo)
        tabla.loc[tabla["disponible_en"] > corte, "valor"] = np.nan
        observaciones[codigo] = tabla[["fecha", "valor"]]
    subastas = datos.subastas.copy()
    if not subastas.empty:
        subastas["fecha"] = pd.to_datetime(subastas["fecha"])
        subastas = subastas.loc[[_instante(x, time(13, 30)) <= corte for x in subastas["fecha"]]]
    es = datos.es_horario.copy()
    if not es.empty:
        instante = pd.to_datetime(es["capturado_en"], utc=True).dt.tz_convert(ZONA_ET) + pd.Timedelta(
            minutes=1
        )
        es = es.loc[instante <= corte]
    return DatosHistoricos(precios, observaciones, subastas, es, datos.dividendos)
