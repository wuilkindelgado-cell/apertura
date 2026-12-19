"""Guarda la predicción del cierre de VOO: la noche anterior, antes de abrir y durante la sesión."""

from __future__ import annotations

import logging
from datetime import date, datetime
from zoneinfo import ZoneInfo

import psycopg

from apertura.db import mapa_series
from apertura.modelo.cierre import VERSION, predecir_cierre, predecir_cierre_nocturno

REGISTRO = logging.getLogger(__name__)
ZONA_ET = ZoneInfo("America/New_York")


def _cierre_anterior(conn: psycopg.Connection, serie_id: int, fecha: date) -> float:
    with conn.cursor() as cursor:
        cursor.execute(
            """select cierre from public.precio_diario
               where serie_id = %s and fecha < %s and cierre is not null
               order by fecha desc limit 1""",
            (serie_id, fecha),
        )
        fila = cursor.fetchone()
    if fila is None:
        raise RuntimeError(f"Falta el cierre anterior de VOO para {fecha}")
    return float(fila[0])


def _movimiento_tipico(conn: psycopg.Connection, serie_id: int, fecha: date) -> float:
    """Rango diario esperado en fracción, sin el multiplicador de eventos (así se midió el modelo)."""
    with conn.cursor() as cursor:
        cursor.execute(
            """select rango_esperado_pct / multiplicador_evento from public.prediccion_rango
               where serie_id = %s and fecha_objetivo = %s
               order by (momento = 'premarket') desc limit 1""",
            (serie_id, fecha),
        )
        fila = cursor.fetchone()
    if fila is None:
        raise RuntimeError(f"Falta el rango esperado de VOO para {fecha}")
    return float(fila[0]) / 100


def guardar_cierre(
    conn: psycopg.Connection,
    fecha: date,
    momento: str,
    variacion_actual: float = 0.0,
    hora_et: float = 9.0,
) -> None:
    """Calcula y hace upsert de una predicción. ``variacion_actual`` es una fracción (0.01 = 1 %)."""
    serie_id = mapa_series(conn).get("VOO")
    if serie_id is None:
        raise RuntimeError("La serie VOO no existe en la tabla serie")
    sigma = _movimiento_tipico(conn, serie_id, fecha)
    prediccion = (
        predecir_cierre_nocturno(sigma)
        if momento == "nocturna"
        else predecir_cierre(variacion_actual, sigma, hora_et)
    )
    with conn.cursor() as cursor:
        cursor.execute(
            """insert into public.prediccion_cierre
                (serie_id, fecha_objetivo, momento, version, cierre_anterior, prob_alza, direccion,
                 acierto_backtest, variacion_actual_pct, variacion_esperada_pct, rango_bajo_pct,
                 rango_alto_pct)
               values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               on conflict (serie_id, fecha_objetivo, momento) do update set
                 generada_en = now(), version = excluded.version,
                 cierre_anterior = excluded.cierre_anterior, prob_alza = excluded.prob_alza,
                 direccion = excluded.direccion, acierto_backtest = excluded.acierto_backtest,
                 variacion_actual_pct = excluded.variacion_actual_pct,
                 variacion_esperada_pct = excluded.variacion_esperada_pct,
                 rango_bajo_pct = excluded.rango_bajo_pct, rango_alto_pct = excluded.rango_alto_pct""",
            (
                serie_id,
                fecha,
                momento,
                VERSION,
                _cierre_anterior(conn, serie_id, fecha),
                prediccion.prob_alza,
                prediccion.direccion,
                prediccion.acierto,
                variacion_actual * 100,
                prediccion.variacion_pct,
                prediccion.bajo_pct,
                prediccion.alto_pct,
            ),
        )
    conn.commit()


def actualizar_en_sesion(conn: psycopg.Connection, precio: float, capturado_en: datetime) -> bool:
    """Recalcula el cierre con el precio del momento; un fallo aquí no detiene las alertas."""
    momento = capturado_en.astimezone(ZONA_ET)
    try:
        serie_id = mapa_series(conn).get("VOO")
        if serie_id is None:
            raise RuntimeError("La serie VOO no existe en la tabla serie")
        with conn.cursor() as cursor:
            cursor.execute(
                "select coalesce(sum(monto), 0) from public.dividendo where serie_id = %s and fecha = %s",
                (serie_id, momento.date()),
            )
            dividendo = float(cursor.fetchone()[0])
        variacion = (precio + dividendo) / _cierre_anterior(conn, serie_id, momento.date()) - 1
        guardar_cierre(conn, momento.date(), "sesion", variacion, momento.hour + momento.minute / 60)
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        REGISTRO.warning("No se pudo actualizar la predicción del cierre", exc_info=True)
        return False
    return True
