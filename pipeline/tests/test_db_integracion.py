from datetime import date

import pandas as pd
import pytest

from apertura.db import registrar_ejecucion, upsert_observaciones, upsert_precios_diarios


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
