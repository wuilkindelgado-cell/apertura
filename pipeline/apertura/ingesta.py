"""Comandos de ingesta de mercados y bonos de Apertura."""

from __future__ import annotations

import argparse
import logging
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from apertura.db import (
    conectar,
    insertar_precio_puntual,
    mapa_series,
    registrar_ejecucion,
    ultima_fecha,
    upsert_observaciones,
    upsert_precios_diarios,
)
from apertura.fuentes.fred import descargar_serie
from apertura.fuentes.mercados import capturar_puntual, descargar_diario

REGISTRO = logging.getLogger(__name__)
INICIO_HISTORICO = date(2010, 1, 1)


def fecha_iso(valor: str) -> date:
    """Valida una fecha de argumentos con el formato ISO requerido."""
    try:
        return date.fromisoformat(valor)
    except ValueError as error:
        raise argparse.ArgumentTypeError("La fecha debe tener formato YYYY-MM-DD") from error


def calcular_desde_incremental(ultima: date | None, desde: date | None = None) -> date:
    """Calcula el inicio, solapando cinco días cuando ya hay datos guardados."""
    if desde is not None:
        return desde
    if ultima is None:
        return INICIO_HISTORICO
    return ultima - timedelta(days=5)


def _ingestar_mercados(conn, desde: date | None, hasta: date | None) -> int:
    series = mapa_series(conn, "yfinance")
    total = 0
    for codigo, serie_id in series.items():
        inicio = calcular_desde_incremental(ultima_fecha(conn, "precio_diario", serie_id), desde)
        datos = descargar_diario([codigo], inicio, hasta)
        datos["serie_id"] = serie_id
        total += upsert_precios_diarios(conn, datos)
        REGISTRO.info("Mercados: %s filas procesadas para %s", len(datos), codigo)
    return total


def _ingestar_bonos(conn, desde: date | None) -> int:
    series = mapa_series(conn, "fred")
    total = 0
    for codigo, serie_id in series.items():
        inicio = calcular_desde_incremental(ultima_fecha(conn, "observacion", serie_id), desde)
        datos = descargar_serie(codigo, inicio)
        datos["serie_id"] = serie_id
        total += upsert_observaciones(conn, datos)
        REGISTRO.info("Bonos: %s filas procesadas para %s", len(datos), codigo)
    return total


def ejecutar_mercados(conn, desde: date | None, hasta: date | None, tarea: str = "mercados") -> None:
    """Ejecuta y registra una ingesta de precios diarios."""
    with registrar_ejecucion(conn, tarea) as ejecucion:
        ejecucion.registros = _ingestar_mercados(conn, desde, hasta)


def ejecutar_bonos(conn, desde: date | None, tarea: str = "bonos") -> None:
    """Ejecuta y registra una ingesta de observaciones FRED."""
    with registrar_ejecucion(conn, tarea) as ejecucion:
        ejecucion.registros = _ingestar_bonos(conn, desde)


def ejecutar_puntual(conn, fecha: date, hora_et: str) -> None:
    """Captura y guarda ES=F en el inicio de la barra indicada."""
    with registrar_ejecucion(conn, "puntual") as ejecucion:
        serie_id = mapa_series(conn).get("ES=F")
        if serie_id is None:
            raise RuntimeError("La serie ES=F no existe en la tabla serie")
        precio = capturar_puntual("ES=F", fecha, hora_et)
        if precio is None:
            return
        zona = ZoneInfo("America/New_York")
        capturado_en = datetime.combine(fecha, time.fromisoformat(hora_et), tzinfo=zona)
        ejecucion.registros = insertar_precio_puntual(conn, serie_id, capturado_en, precio)
        REGISTRO.info("Captura puntual guardada: ES=F %s = %s", hora_et, precio)


def crear_parser() -> argparse.ArgumentParser:
    """Construye el parser de la interfaz de línea de comandos."""
    parser = argparse.ArgumentParser(description="Ingesta de datos de Apertura")
    subcomandos = parser.add_subparsers(dest="comando", required=True)
    mercados = subcomandos.add_parser("mercados")
    mercados.add_argument("--desde", type=fecha_iso)
    mercados.add_argument("--hasta", type=fecha_iso)
    bonos = subcomandos.add_parser("bonos")
    bonos.add_argument("--desde", type=fecha_iso)
    puntual = subcomandos.add_parser("puntual")
    puntual.add_argument("--fecha", type=fecha_iso)
    puntual.add_argument("--hora", choices=["09:30", "16:00"], required=True)
    todo = subcomandos.add_parser("todo")
    todo.add_argument("--desde", type=fecha_iso)
    todo.add_argument("--hasta", type=fecha_iso)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Ejecuta un comando de ingesta y devuelve el código de salida apropiado."""
    argumentos = crear_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        with conectar() as conn:
            if argumentos.comando == "mercados":
                ejecutar_mercados(conn, argumentos.desde, argumentos.hasta)
            elif argumentos.comando == "bonos":
                ejecutar_bonos(conn, argumentos.desde)
            elif argumentos.comando == "puntual":
                hoy_et = datetime.now(ZoneInfo("America/New_York")).date()
                ejecutar_puntual(conn, argumentos.fecha or hoy_et, argumentos.hora)
            else:
                with registrar_ejecucion(conn, "todo") as ejecucion:
                    ejecucion.registros = _ingestar_mercados(conn, argumentos.desde, argumentos.hasta)
                    ejecucion.registros += _ingestar_bonos(conn, argumentos.desde)
    except Exception as error:
        REGISTRO.error("La ingesta falló: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
