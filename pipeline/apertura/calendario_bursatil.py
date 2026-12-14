"""Calendario de la NYSE y ventanas de las tareas programadas."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pandas_market_calendars as mcal

ZONA_ET = ZoneInfo("America/New_York")
_NYSE = mcal.get_calendar("NYSE")


def _fecha(fecha: date | datetime) -> date:
    """Normaliza una fecha o fecha-hora a fecha de calendario."""
    return fecha.date() if isinstance(fecha, datetime) else fecha


def es_dia_de_mercado(fecha: date | datetime) -> bool:
    """Indica si la NYSE abre en la fecha, incluidos los días de cierre temprano."""
    dia = _fecha(fecha)
    return not _NYSE.valid_days(dia, dia).empty


def siguiente_dia_de_mercado(fecha: date | datetime) -> date:
    """Devuelve el primer día de mercado estrictamente posterior a ``fecha``."""
    candidato = _fecha(fecha) + timedelta(days=1)
    while not es_dia_de_mercado(candidato):
        candidato += timedelta(days=1)
    return candidato


def dia_de_mercado_anterior(fecha: date | datetime) -> date:
    """Devuelve el último día de mercado estrictamente anterior a ``fecha``."""
    candidato = _fecha(fecha) - timedelta(days=1)
    while not es_dia_de_mercado(candidato):
        candidato -= timedelta(days=1)
    return candidato


def ventana(tarea: str, ahora: datetime) -> bool:
    """Comprueba si ``ahora`` cae en la ventana ET de una tarea diaria."""
    if ahora.tzinfo is None:
        raise ValueError("ahora debe incluir zona horaria")
    ahora_et = ahora.astimezone(ZONA_ET)
    if not es_dia_de_mercado(ahora_et.date()):
        return False
    if tarea == "manana":
        return time(8, 30) <= ahora_et.time() <= time(9, 29)
    if tarea == "noche":
        return time(16, 15) <= ahora_et.time() <= time(23, 59, 59, 999999)
    raise ValueError(f"Tarea no admitida: {tarea}")
