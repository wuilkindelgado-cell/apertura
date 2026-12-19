"""Cambio de contrato de los futuros ES (tercer viernes de marzo, junio, septiembre y diciembre).

``ES=F`` de Yahoo salta de un contrato al siguiente en esos días, y los dos tienen precios distintos
(~0,9 %). Comparar el cierre de uno con el precio del otro inventa un movimiento que no ocurrió:
el 14-12-2026 marcaba +1,22 % y VOO abrió en +0,30 %. En esa ventana se contrasta con VOO premarket.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

from apertura.features.dataset import HORA_ES_PREMARKET, DatosHistoricos

REGISTRO = logging.getLogger(__name__)
ZONA_ET = ZoneInfo("America/New_York")
DIFERENCIA_MAXIMA = 0.004


def cerca_del_vencimiento(fecha: date) -> bool:
    """Desde el domingo anterior al tercer viernes hasta el martes siguiente."""
    if fecha.month % 3:
        return False
    primero = fecha.replace(day=1)
    tercer_viernes = primero + timedelta(days=(4 - primero.weekday()) % 7 + 14)
    return -5 <= (fecha - tercer_viernes).days <= 4


def precio_premarket_voo(fecha: date) -> float:
    """Último precio de VOO antes de la apertura de ``fecha``."""
    import yfinance as yf

    datos = yf.download(
        "VOO",
        period="1d",
        interval="1m",
        prepost=True,
        auto_adjust=False,
        progress=False,
        threads=False,
        multi_level_index=False,
    )
    if datos is None or datos.empty:
        raise RuntimeError("Yahoo no devolvió precios premarket de VOO")
    indice = pd.to_datetime(datos.index, utc=True).tz_convert(ZONA_ET)
    limite = datetime.combine(fecha, datetime.min.time(), ZONA_ET) + timedelta(hours=9, minutes=30)
    cierres = pd.to_numeric(datos["Close"], errors="coerce")
    validos = cierres[(indice.date == fecha) & (indice < limite)].dropna()
    if validos.empty:
        raise RuntimeError(f"No hay precio premarket de VOO para {fecha}")
    return float(validos.iloc[-1])


def corregir_salto_de_contrato(
    datos: DatosHistoricos, fecha: date, obtener_precio: Callable[[date], float] = precio_premarket_voo
) -> DatosHistoricos:
    """Sustituye la barra de ES de ``fecha`` si su variación no cuadra con la de VOO."""
    if not cerca_del_vencimiento(fecha) or datos.es_horario.empty:
        return datos
    es = datos.es_horario.copy()
    captura = pd.to_datetime(es["capturado_en"], utc=True).dt.tz_convert(ZONA_ET)
    barra = (captura.dt.date == fecha) & (captura.dt.hour == HORA_ES_PREMARKET)
    previas = es.loc[(captura.dt.date < fecha) & (captura.dt.hour == 16)]
    voo = datos.precios.get("VOO", pd.DataFrame(columns=["fecha", "cierre"]))
    voo = voo.loc[pd.to_datetime(voo["fecha"]).dt.date < fecha].sort_values("fecha")
    if not barra.any() or previas.empty or voo.empty:
        return datos
    cierre_es = float(previas.loc[captura[previas.index].idxmax(), "precio"])
    variacion_es = float(es.loc[barra, "precio"].iloc[-1]) / cierre_es - 1
    try:
        variacion_voo = obtener_precio(fecha) / float(voo["cierre"].iloc[-1]) - 1
    except Exception as error:
        REGISTRO.warning("No se pudo contrastar el cambio de contrato de ES: %s", error)
        return datos
    if abs(variacion_es - variacion_voo) <= DIFERENCIA_MAXIMA:
        return datos
    REGISTRO.warning(
        "Cambio de contrato de ES: marca %+.2f %% y VOO %+.2f %%; se usa VOO",
        variacion_es * 100,
        variacion_voo * 100,
    )
    es["precio"] = pd.to_numeric(es["precio"]).astype(float)
    es.loc[barra, "precio"] = cierre_es * (1 + variacion_voo)
    return replace(datos, es_horario=es)
