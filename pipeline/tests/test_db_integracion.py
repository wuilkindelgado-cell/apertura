from datetime import UTC, date, datetime
from decimal import Decimal

import pandas as pd
import pytest

from apertura.db import (
    insertar_noticias,
    insertar_precios_puntuales,
    registrar_ejecucion,
    upsert_dividendos,
    upsert_eventos,
    upsert_observaciones,
    upsert_precios_diarios,
    upsert_subastas,
)


@pytest.mark.integracion
def test_upserts_son_idempotentes_y_actualizan(conexion_integracion) -> None:
    precios = pd.DataFrame(
        [
            {
                "serie_id": 1,
                "fecha": date(2026, 1, 2),
                "apertura": 100,
                "maximo": 102,
                "minimo": 99,
                "cierre": 101,
                "volumen": 10,
            }
        ]
    )
    assert upsert_precios_diarios(conexion_integracion, precios) == 1
    precios.loc[0, "cierre"] = 103
    assert upsert_precios_diarios(conexion_integracion, precios) == 1
    observaciones = pd.DataFrame([{"serie_id": 13, "fecha": date(2026, 1, 2), "valor": 4.5}])
    upsert_observaciones(conexion_integracion, observaciones)
    with conexion_integracion.cursor() as cursor:
        cursor.execute("select count(*), max(cierre) from precio_diario")
        assert cursor.fetchone() == (1, 103)
        cursor.execute("select valor from observacion")
        assert cursor.fetchone() == (4.5,)


@pytest.mark.integracion
def test_dividendos_y_precios_horarios_son_idempotentes(conexion_integracion) -> None:
    dividendos = pd.DataFrame([{"serie_id": 1, "fecha": date(2026, 9, 28), "monto": 1.823457}])
    capturas = pd.DataFrame(
        [
            {
                "serie_id": 2,
                "capturado_en": datetime(2026, 9, 28, 9, tzinfo=UTC),
                "precio": 6500.25,
            }
        ]
    )

    assert upsert_dividendos(conexion_integracion, dividendos) == 1
    dividendos.loc[0, "monto"] = 1.9
    assert upsert_dividendos(conexion_integracion, dividendos) == 1
    assert insertar_precios_puntuales(conexion_integracion, capturas) == 1
    assert insertar_precios_puntuales(conexion_integracion, capturas) == 0
    with conexion_integracion.cursor() as cursor:
        cursor.execute("select monto from dividendo where serie_id = 1")
        assert cursor.fetchone() == (Decimal("1.9"),)
        cursor.execute("select count(*) from precio_puntual where serie_id = 2")
        assert cursor.fetchone() == (1,)


@pytest.mark.integracion
def test_registrar_ejecucion_guarda_ok_y_error(conexion_integracion) -> None:
    with registrar_ejecucion(conexion_integracion, "correcta") as ejecucion:
        ejecucion.registros = 7
    with pytest.raises(ValueError, match="fallo esperado"):
        with registrar_ejecucion(conexion_integracion, "fallida"):
            raise ValueError("fallo esperado")
    with conexion_integracion.cursor() as cursor:
        cursor.execute("select tarea, estado, registros, error from ejecucion_pipeline order by id")
        filas = cursor.fetchall()
    assert filas[0] == ("correcta", "ok", 7, None)
    assert filas[1][0:3] == ("fallida", "error", 0)
    assert "fallo esperado" in filas[1][3]


@pytest.mark.integracion
def test_upserts_de_subastas_y_eventos_son_idempotentes(conexion_integracion) -> None:
    subastas = pd.DataFrame(
        [
            {
                "fecha": date(2026, 1, 2),
                "tipo": "FRN",
                "plazo": "2-Year",
                "monto_ofrecido": 100,
                "tasa_alta": 4.2,
                "bid_to_cover": 2.5,
                "pct_indirectos": 45,
                "cusip": "912000AA1",
            }
        ]
    )
    eventos = pd.DataFrame(
        [
            {
                "fecha_hora": "2026-01-02T14:00:00+00:00",
                "nombre": "Evento de prueba",
                "tipo": "pce",
                "importancia": 3,
                "previsto": "0.2%",
                "real": None,
                "anterior": "0.1%",
                "fuente": "BEA",
            }
        ]
    )
    assert upsert_subastas(conexion_integracion, subastas) == 1
    assert upsert_subastas(conexion_integracion, subastas) == 1
    eventos.loc[0, "real"] = "0.3%"
    assert upsert_eventos(conexion_integracion, eventos) == 1
    assert upsert_eventos(conexion_integracion, eventos) == 1
    with conexion_integracion.cursor() as cursor:
        cursor.execute("select count(*), max(tipo) from subasta_tesoro")
        assert cursor.fetchone() == (1, "FRN")
        cursor.execute("select count(*), max(real), max(fuente) from evento_economico")
        assert cursor.fetchone() == (1, "0.3%", "BEA")


def test_insertar_noticias_es_idempotente(conexion_integracion) -> None:
    noticia = {
        "fuente_id": 1,
        "titulo": "La Reserva Federal publica un comunicado",
        "url": "https://ejemplo.test/noticia",
        "publicada_en": datetime(2026, 1, 2, tzinfo=UTC),
        "resumen": "Resumen de prueba",
        "categoria": "fed",
        "sentimiento": None,
        "relevancia": 0.8,
    }

    assert insertar_noticias(conexion_integracion, [noticia]) == 1
    assert isinstance(noticia["id_noticia"], int)
    assert insertar_noticias(conexion_integracion, [noticia]) == 0
    with conexion_integracion.cursor() as cursor:
        cursor.execute("select count(*) from noticia where url = %s", (noticia["url"],))
        assert cursor.fetchone() == (1,)
