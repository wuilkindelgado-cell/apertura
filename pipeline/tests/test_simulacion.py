"""Pruebas de la regla y la persistencia del paper trading."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd
import pytest

from apertura.db import mapa_series, upsert_dividendos, upsert_precios_diarios
from apertura.simulacion import calcular_operacion, ejecutar_simulacion


def test_calcular_operacion_incluye_dividendo_y_no_operar() -> None:
    compra = calcular_operacion(
        Decimal("10000"),
        0.57,
        0.55,
        Decimal("100"),
        Decimal("102"),
        Decimal("1"),
    )
    # 100 participaciones × (102 + 1 - 100) = 300.
    assert compra.accion == "compra"
    assert compra.cantidad == Decimal("100")
    assert compra.ganancia == Decimal("300")

    sin_operar = calcular_operacion(Decimal("10300"), 0.50, 0.55)
    assert sin_operar.accion == "sin_operar"
    assert sin_operar.cantidad is None
    assert sin_operar.ganancia == Decimal("0")


@pytest.mark.integracion
def test_paper_trading_reinvierte_es_idempotente_y_registra_ejecucion(conexion_integracion) -> None:
    ids = mapa_series(conexion_integracion)
    with conexion_integracion.cursor() as cursor:
        cursor.execute(
            """insert into auth.users (email, raw_user_meta_data)
               values ('simulacion@prueba.local', '{"nombre":"Simulación"}'::jsonb)
               returning id"""
        )
        perfil_id = cursor.fetchone()[0]
        cursor.execute(
            """insert into public.modelo (serie_id, version, algoritmo, activo)
               values (%s, 'simulacion-voo-v1', 'prueba', true) returning id""",
            (ids["VOO"],),
        )
        modelo_voo = cursor.fetchone()[0]
        cursor.execute(
            """insert into public.modelo (serie_id, version, algoritmo, activo)
               values (%s, 'simulacion-es-v1', 'prueba', true) returning id""",
            (ids["ES=F"],),
        )
        modelo_es = cursor.fetchone()[0]
        cursor.executemany(
            """insert into public.prediccion
                 (modelo_id, serie_id, fecha_objetivo, momento, prob_alza, direccion, confianza)
               values (%s, %s, %s, 'nocturna', %s, 'neutral', 'baja')""",
            [
                (modelo_voo, ids["VOO"], date(2026, 6, 2), 0.57),
                (modelo_voo, ids["VOO"], date(2026, 6, 3), 0.57),
                (modelo_es, ids["ES=F"], date(2026, 6, 3), 0.50),
            ],
        )
    conexion_integracion.commit()

    precios: list[dict[str, object]] = []
    for codigo, valores in {
        "VOO": [(100, 100), (102, 103), (105, 106)],
        "SPY": [(500, 500), (501, 502), (503, 504)],
    }.items():
        for fecha, (apertura, cierre) in zip(
            (date(2026, 6, 1), date(2026, 6, 2), date(2026, 6, 3)), valores, strict=True
        ):
            precios.append(
                {
                    "serie_id": ids[codigo],
                    "fecha": fecha,
                    "apertura": apertura,
                    "maximo": cierre,
                    "minimo": apertura,
                    "cierre": cierre,
                    "volumen": 1,
                }
            )
    upsert_precios_diarios(conexion_integracion, pd.DataFrame(precios))
    upsert_dividendos(
        conexion_integracion,
        pd.DataFrame([{"serie_id": ids["VOO"], "fecha": date(2026, 6, 2), "monto": 1}]),
    )

    assert ejecutar_simulacion(conexion_integracion, date(2026, 6, 2)) == 1
    assert ejecutar_simulacion(conexion_integracion, date(2026, 6, 3)) == 2
    assert ejecutar_simulacion(conexion_integracion, date(2026, 6, 3)) == 2

    with conexion_integracion.cursor() as cursor:
        cursor.execute(
            """select o.fecha, o.accion, o.cantidad, o.ganancia
               from public.operacion_simulada o
               join public.cartera_simulada c on c.id = o.cartera_id
               where c.perfil_id = %s and c.serie_id = %s
               order by o.fecha""",
            (perfil_id, ids["VOO"]),
        )
        operaciones_voo = cursor.fetchall()
        cursor.execute(
            """select accion, cantidad, ganancia from public.operacion_simulada o
               join public.cartera_simulada c on c.id = o.cartera_id
               where c.perfil_id = %s and c.serie_id = %s""",
            (perfil_id, ids["ES=F"]),
        )
        operacion_es = cursor.fetchone()
        cursor.execute(
            """select estado, registros from public.ejecucion_pipeline
               where tarea = 'paper-trading' order by id desc limit 1"""
        )
        ejecucion = cursor.fetchone()

    # Día 2: 10000 / 100 × (102 + 1 - 100) = 300; capital siguiente = 10300.
    assert operaciones_voo[0] == (date(2026, 6, 2), "compra", Decimal("100"), Decimal("300"))
    # Día 3 reinvierte 10300: 10300 / 103 = 100 participaciones; gana 200.
    assert operaciones_voo[1] == (date(2026, 6, 3), "compra", Decimal("100"), Decimal("200"))
    assert operacion_es == ("sin_operar", None, Decimal("0"))
    assert ejecucion == ("ok", 2)
