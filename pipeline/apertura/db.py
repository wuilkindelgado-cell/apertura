"""Acceso a PostgreSQL para las ingestas del pipeline."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime

import pandas as pd
import psycopg

from apertura.config import url_base_datos


@dataclass
class Ejecucion:
    """Contador mutable que el bloque de una ejecución actualiza."""

    registros: int = 0


def conectar() -> psycopg.Connection:
    """Abre una conexión usando la URL configurada del proyecto."""
    return psycopg.connect(url_base_datos())


def mapa_series(conn: psycopg.Connection, proveedor: str | None = None) -> dict[str, int]:
    """Obtiene los IDs de las series, opcionalmente filtrados por proveedor."""
    consulta = "select codigo, id from public.serie"
    parametros: tuple[str, ...] = ()
    if proveedor is not None:
        consulta += " where proveedor = %s"
        parametros = (proveedor,)
    with conn.cursor() as cursor:
        cursor.execute(consulta, parametros)
        return dict(cursor.fetchall())


def _filas(df: pd.DataFrame, columnas: list[str]) -> list[tuple[object, ...]]:
    """Convierte un DataFrame en tuplas aptas para psycopg, conservando NULL."""
    faltantes = set(columnas) - set(df.columns)
    if faltantes:
        raise ValueError(f"Faltan columnas para insertar: {', '.join(sorted(faltantes))}")
    limpio = df[columnas].where(pd.notna(df[columnas]), None)
    return [tuple(fila) for fila in limpio.itertuples(index=False, name=None)]


def upsert_precios_diarios(conn: psycopg.Connection, df: pd.DataFrame) -> int:
    """Inserta o actualiza precios diarios y devuelve las filas procesadas."""
    columnas = ["serie_id", "fecha", "apertura", "maximo", "minimo", "cierre", "volumen"]
    filas = _filas(df, columnas)
    if not filas:
        return 0
    consulta = """
        insert into public.precio_diario
          (serie_id, fecha, apertura, maximo, minimo, cierre, volumen)
        values (%s, %s, %s, %s, %s, %s, %s)
        on conflict (serie_id, fecha) do update set
          apertura = excluded.apertura,
          maximo = excluded.maximo,
          minimo = excluded.minimo,
          cierre = excluded.cierre,
          volumen = excluded.volumen
    """
    with conn.cursor() as cursor:
        cursor.executemany(consulta, filas)
    conn.commit()
    return len(filas)


def upsert_dividendos(conn: psycopg.Connection, df: pd.DataFrame) -> int:
    """Inserta o actualiza dividendos identificados por serie y fecha ex-dividendo."""
    columnas = ["serie_id", "fecha", "monto"]
    filas = _filas(df, columnas)
    if not filas:
        return 0
    consulta = """
        insert into public.dividendo (serie_id, fecha, monto)
        values (%s, %s, %s)
        on conflict (serie_id, fecha) do update set monto = excluded.monto
    """
    with conn.cursor() as cursor:
        cursor.executemany(consulta, filas)
    conn.commit()
    return len(filas)


def upsert_observaciones(conn: psycopg.Connection, df: pd.DataFrame) -> int:
    """Inserta o actualiza observaciones de series económicas."""
    columnas = ["serie_id", "fecha", "valor"]
    filas = _filas(df, columnas)
    if not filas:
        return 0
    consulta = """
        insert into public.observacion (serie_id, fecha, valor)
        values (%s, %s, %s)
        on conflict (serie_id, fecha) do update set valor = excluded.valor
    """
    with conn.cursor() as cursor:
        cursor.executemany(consulta, filas)
    conn.commit()
    return len(filas)


def upsert_subastas(conn: psycopg.Connection, df: pd.DataFrame) -> int:
    """Inserta o actualiza resultados de subastas identificados por CUSIP y fecha."""
    columnas = [
        "fecha",
        "tipo",
        "plazo",
        "monto_ofrecido",
        "tasa_alta",
        "bid_to_cover",
        "pct_indirectos",
        "cusip",
    ]
    filas = _filas(df, columnas)
    if not filas:
        return 0
    consulta = """
        insert into public.subasta_tesoro
          (fecha, tipo, plazo, monto_ofrecido, tasa_alta, bid_to_cover, pct_indirectos, cusip)
        values (%s, %s, %s, %s, %s, %s, %s, %s)
        on conflict (cusip, fecha) do update set
          tipo = excluded.tipo,
          plazo = excluded.plazo,
          monto_ofrecido = excluded.monto_ofrecido,
          tasa_alta = excluded.tasa_alta,
          bid_to_cover = excluded.bid_to_cover,
          pct_indirectos = excluded.pct_indirectos
    """
    with conn.cursor() as cursor:
        cursor.executemany(consulta, filas)
    conn.commit()
    return len(filas)


def upsert_eventos(conn: psycopg.Connection, df: pd.DataFrame) -> int:
    """Inserta o actualiza eventos económicos identificados por momento y nombre."""
    columnas = [
        "fecha_hora",
        "nombre",
        "tipo",
        "importancia",
        "previsto",
        "real",
        "anterior",
        "fuente",
    ]
    filas = _filas(df, columnas)
    if not filas:
        return 0
    consulta = """
        insert into public.evento_economico
          (fecha_hora, nombre, tipo, importancia, previsto, real, anterior, fuente)
        values (%s, %s, %s, %s, %s, %s, %s, %s)
        on conflict (fecha_hora, nombre) do update set
          tipo = excluded.tipo,
          importancia = excluded.importancia,
          previsto = excluded.previsto,
          real = excluded.real,
          anterior = excluded.anterior,
          fuente = excluded.fuente
    """
    with conn.cursor() as cursor:
        cursor.executemany(consulta, filas)
    conn.commit()
    return len(filas)


def insertar_precio_puntual(
    conn: psycopg.Connection, serie_id: int, capturado_en: datetime, precio: float
) -> int:
    """Guarda una captura sin reemplazar otra con la misma marca temporal."""
    consulta = """
        insert into public.precio_puntual (serie_id, capturado_en, precio)
        values (%s, %s, %s)
        on conflict (serie_id, capturado_en) do nothing
    """
    with conn.cursor() as cursor:
        cursor.execute(consulta, (serie_id, capturado_en, precio))
        afectados = cursor.rowcount
    conn.commit()
    return afectados


def insertar_precios_puntuales(conn: psycopg.Connection, df: pd.DataFrame) -> int:
    """Guarda en lote capturas nuevas, sin reemplazar una marca temporal existente."""
    columnas = ["serie_id", "capturado_en", "precio"]
    filas = _filas(df, columnas)
    if not filas:
        return 0
    consulta = """
        insert into public.precio_puntual (serie_id, capturado_en, precio)
        values (%s, %s, %s)
        on conflict (serie_id, capturado_en) do nothing
    """
    with conn.cursor() as cursor:
        cursor.executemany(consulta, filas)
        afectados = cursor.rowcount
    conn.commit()
    return afectados


def insertar_noticias(conn: psycopg.Connection, noticias: list[dict[str, object]]) -> int:
    """Inserta noticias nuevas y marca en cada diccionario las filas efectivamente creadas."""
    if not noticias:
        return 0
    consulta = """
        insert into public.noticia
          (fuente_id, titulo, url, publicada_en, resumen, categoria, sentimiento, relevancia)
        values (%(fuente_id)s, %(titulo)s, %(url)s, %(publicada_en)s, %(resumen)s,
                %(categoria)s, %(sentimiento)s, %(relevancia)s)
        on conflict (url) do nothing
        returning id
    """
    nuevas = 0
    with conn.cursor() as cursor:
        for noticia in noticias:
            noticia.pop("id_noticia", None)
            cursor.execute(consulta, noticia)
            fila = cursor.fetchone()
            if fila is not None:
                noticia["id_noticia"] = fila[0]
                nuevas += 1
    conn.commit()
    return nuevas


def actualizar_sentimientos(conn: psycopg.Connection, puntuaciones: list[tuple[int, float]]) -> None:
    """Guarda los sentimientos calculados únicamente para noticias recién insertadas."""
    if not puntuaciones:
        return
    with conn.cursor() as cursor:
        cursor.executemany(
            "update public.noticia set sentimiento = %s where id = %s",
            [(sentimiento, noticia_id) for noticia_id, sentimiento in puntuaciones],
        )
    conn.commit()


def ultima_fecha(conn: psycopg.Connection, tabla: str, serie_id: int) -> date | None:
    """Devuelve la última fecha de una tabla temporal de serie permitida."""
    tablas_permitidas = {"precio_diario", "observacion"}
    if tabla not in tablas_permitidas:
        raise ValueError(f"Tabla no permitida: {tabla}")
    with conn.cursor() as cursor:
        cursor.execute(f"select max(fecha) from public.{tabla} where serie_id = %s", (serie_id,))
        return cursor.fetchone()[0]


@contextmanager
def registrar_ejecucion(conn: psycopg.Connection, tarea: str) -> Iterator[Ejecucion]:
    """Registra el ciclo completo de una tarea, incluso cuando el bloque falla."""
    with conn.cursor() as cursor:
        cursor.execute(
            "insert into public.ejecucion_pipeline (tarea, inicio) values (%s, now()) returning id",
            (tarea,),
        )
        ejecucion_id = cursor.fetchone()[0]
    conn.commit()
    ejecucion = Ejecucion()
    try:
        yield ejecucion
    except Exception as error:
        conn.rollback()
        with conn.cursor() as cursor:
            cursor.execute(
                """
                update public.ejecucion_pipeline
                set fin = now(), estado = 'error', registros = %s, error = %s
                where id = %s
                """,
                (ejecucion.registros, str(error), ejecucion_id),
            )
        conn.commit()
        raise
    else:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                update public.ejecucion_pipeline
                set fin = now(), estado = 'ok', registros = %s, error = null
                where id = %s
                """,
                (ejecucion.registros, ejecucion_id),
            )
        conn.commit()
