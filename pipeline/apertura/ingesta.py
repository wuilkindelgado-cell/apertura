"""Comandos de ingesta de mercados y bonos de Apertura."""

from __future__ import annotations

import argparse
import logging
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

from apertura.db import (
    actualizar_sentimientos,
    conectar,
    insertar_noticias,
    insertar_precio_puntual,
    insertar_precios_puntuales,
    mapa_series,
    registrar_ejecucion,
    ultima_fecha,
    upsert_dividendos,
    upsert_eventos,
    upsert_observaciones,
    upsert_precios_diarios,
    upsert_subastas,
)
from apertura.fuentes.calendario import (
    descargar_bea,
    descargar_bls,
    descargar_fomc,
    descargar_subastas_anunciadas,
)
from apertura.fuentes.fred import descargar_serie
from apertura.fuentes.mercados import (
    capturar_puntual,
    descargar_diario,
    descargar_dividendos,
    descargar_es_horario,
)
from apertura.fuentes.noticias import descargar_noticias
from apertura.fuentes.subastas import descargar_historico, descargar_recientes

REGISTRO = logging.getLogger(__name__)
INICIO_HISTORICO = date(2010, 1, 1)
CODIGOS_DIVIDENDOS = ["VOO", "SPY"]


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


def _ingestar_mercados(
    conn, desde: date | None, hasta: date | None, incluir_hoy_extranjeros: bool = False
) -> int:
    series = mapa_series(conn, "yfinance")
    total = 0
    for codigo, serie_id in series.items():
        inicio = calcular_desde_incremental(ultima_fecha(conn, "precio_diario", serie_id), desde)
        datos = descargar_diario([codigo], inicio, hasta, incluir_hoy_extranjeros=incluir_hoy_extranjeros)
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


def _ingestar_dividendos(conn) -> int:
    """Carga los dividendos de los ETF usados como referencias del modelo."""
    series = mapa_series(conn, "yfinance")
    faltantes = set(CODIGOS_DIVIDENDOS) - set(series)
    if faltantes:
        raise RuntimeError(f"No existen las series de dividendos: {', '.join(sorted(faltantes))}")
    datos = descargar_dividendos(CODIGOS_DIVIDENDOS)
    datos["serie_id"] = datos["codigo"].map(series)
    total = upsert_dividendos(conn, datos)
    REGISTRO.info("Dividendos: %s filas procesadas", total)
    return total


def _ingestar_es_horario(conn, dias: int) -> int:
    """Carga precios Open horarios de ES=F como capturas puntuales idempotentes."""
    serie_id = mapa_series(conn, "yfinance").get("ES=F")
    if serie_id is None:
        raise RuntimeError("La serie ES=F no existe en la tabla serie")
    datos = descargar_es_horario(dias)
    datos["serie_id"] = serie_id
    total = insertar_precios_puntuales(conn, datos)
    REGISTRO.info("ES horario: %s filas nuevas", total)
    return total


def _ingestar_subastas(conn, desde: date | None) -> int:
    """Carga resultados recientes y, cuando se solicita, el histórico de Fiscal Data."""
    conjuntos: list[pd.DataFrame] = []
    if desde is not None:
        conjuntos.append(descargar_historico(desde))
    conjuntos.append(descargar_recientes(30))
    datos = pd.concat(conjuntos, ignore_index=True)
    total = upsert_subastas(conn, datos)
    REGISTRO.info("Subastas: %s filas procesadas", total)
    return total


def _ingestar_calendario(conn) -> int:
    """Carga los calendarios FOMC, BLS, BEA y las subastas anunciadas."""
    datos = pd.concat(
        [descargar_fomc(), descargar_bls(), descargar_bea(), descargar_subastas_anunciadas()],
        ignore_index=True,
    )
    total = upsert_eventos(conn, datos)
    REGISTRO.info("Calendario: %s filas procesadas", total)
    return total


def _ingestar_noticias(conn) -> int:
    """Guarda noticias RSS y puntúa solo las filas recién insertadas cuando FinBERT está disponible."""
    noticias = descargar_noticias(conn)
    nuevas = insertar_noticias(conn, noticias)
    recientes = [noticia for noticia in noticias if "id_noticia" in noticia]
    if not recientes:
        REGISTRO.info("Noticias: no hay filas nuevas")
        return 0
    try:
        from apertura.nlp.sentimiento import puntuar

        textos = [f"{noticia['titulo']}. {noticia['resumen']}" for noticia in recientes]
        sentimientos = puntuar(textos)
    except ImportError:
        REGISTRO.warning("El grupo nlp no está instalado; las noticias se guardaron sin sentimiento")
        return nuevas
    actualizar_sentimientos(
        conn,
        [
            (int(noticia["id_noticia"]), sentimiento)
            for noticia, sentimiento in zip(recientes, sentimientos, strict=True)
        ],
    )
    REGISTRO.info("Noticias: %s filas nuevas; sentimiento FinBERT calculado", nuevas)
    return nuevas


def ejecutar_mercados(
    conn,
    desde: date | None,
    hasta: date | None,
    tarea: str = "mercados",
    incluir_hoy_extranjeros: bool = False,
) -> None:
    """Ejecuta y registra una ingesta de precios diarios."""
    with registrar_ejecucion(conn, tarea) as ejecucion:
        ejecucion.registros = _ingestar_mercados(conn, desde, hasta, incluir_hoy_extranjeros)


def ejecutar_bonos(conn, desde: date | None, tarea: str = "bonos") -> None:
    """Ejecuta y registra una ingesta de observaciones FRED."""
    with registrar_ejecucion(conn, tarea) as ejecucion:
        ejecucion.registros = _ingestar_bonos(conn, desde)


def ejecutar_dividendos(conn, tarea: str = "dividendos") -> None:
    """Ejecuta y registra una ingesta de dividendos."""
    with registrar_ejecucion(conn, tarea) as ejecucion:
        ejecucion.registros = _ingestar_dividendos(conn)


def ejecutar_es_horario(conn, dias: int, tarea: str = "es-horario") -> None:
    """Ejecuta y registra una ingesta de barras horarias de ES=F."""
    with registrar_ejecucion(conn, tarea) as ejecucion:
        ejecucion.registros = _ingestar_es_horario(conn, dias)


def ejecutar_subastas(conn, desde: date | None, tarea: str = "subastas") -> None:
    """Ejecuta y registra la ingesta de subastas del Tesoro."""
    with registrar_ejecucion(conn, tarea) as ejecucion:
        ejecucion.registros = _ingestar_subastas(conn, desde)


def ejecutar_calendario(conn, tarea: str = "calendario") -> None:
    """Ejecuta y registra la ingesta del calendario económico."""
    with registrar_ejecucion(conn, tarea) as ejecucion:
        ejecucion.registros = _ingestar_calendario(conn)


def ejecutar_noticias(conn, tarea: str = "noticias", *, registrar: bool = True) -> int:
    """Ejecuta la ingesta RSS y opcionalmente registra su propia ejecución."""
    if not registrar:
        return _ingestar_noticias(conn)
    with registrar_ejecucion(conn, tarea) as ejecucion:
        ejecucion.registros = _ingestar_noticias(conn)
    return ejecucion.registros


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
    mercados.add_argument("--incluir-hoy-extranjeros", action="store_true")
    bonos = subcomandos.add_parser("bonos")
    bonos.add_argument("--desde", type=fecha_iso)
    subcomandos.add_parser("dividendos")
    es_horario = subcomandos.add_parser("es-horario")
    es_horario.add_argument("--dias", type=int, default=10)
    subastas = subcomandos.add_parser("subastas")
    subastas.add_argument("--desde", type=fecha_iso)
    subcomandos.add_parser("calendario")

    subcomandos.add_parser("noticias")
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
                ejecutar_mercados(
                    conn,
                    argumentos.desde,
                    argumentos.hasta,
                    incluir_hoy_extranjeros=argumentos.incluir_hoy_extranjeros,
                )
            elif argumentos.comando == "bonos":
                ejecutar_bonos(conn, argumentos.desde)
            elif argumentos.comando == "dividendos":
                ejecutar_dividendos(conn)
            elif argumentos.comando == "es-horario":
                ejecutar_es_horario(conn, argumentos.dias)
            elif argumentos.comando == "subastas":
                ejecutar_subastas(conn, argumentos.desde)
            elif argumentos.comando == "calendario":
                ejecutar_calendario(conn)
            elif argumentos.comando == "puntual":
                hoy_et = datetime.now(ZoneInfo("America/New_York")).date()
                ejecutar_puntual(conn, argumentos.fecha or hoy_et, argumentos.hora)
            elif argumentos.comando == "noticias":
                ejecutar_noticias(conn)
            else:
                with registrar_ejecucion(conn, "todo") as ejecucion:
                    ejecucion.registros = _ingestar_mercados(conn, argumentos.desde, argumentos.hasta)
                    ejecucion.registros += _ingestar_bonos(conn, argumentos.desde)
                    ejecucion.registros += _ingestar_dividendos(conn)
                    ejecucion.registros += _ingestar_es_horario(conn, 10)
                    ejecucion.registros += _ingestar_subastas(conn, argumentos.desde)
                    ejecucion.registros += _ingestar_calendario(conn)

                    ejecucion.registros += _ingestar_noticias(conn)
    except Exception as error:
        REGISTRO.error("La ingesta falló: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
