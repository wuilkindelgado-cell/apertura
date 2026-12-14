"""Pruebas del reentrenamiento semanal."""

from __future__ import annotations

import os
from datetime import date

import pandas as pd
import pytest

from apertura.features.dataset import DatosHistoricos
from apertura.modelo import semanal


@pytest.mark.integracion
def test_semanal_guarda_selecciones_avisa_y_registra_ok(conexion_integracion, monkeypatch, tmp_path) -> None:
    datos = DatosHistoricos(
        precios={
            "VOO": pd.DataFrame({"fecha": pd.to_datetime(["2026-12-10"]), "apertura": [1]}),
            "SPY": pd.DataFrame({"fecha": pd.to_datetime(["2026-12-11"]), "apertura": [1]}),
        }
    )
    selecciones = {
        "voo:premarket": {"acierto_linea_base": 0.85, "ic_supera_linea_base": True},
        "es_proxy:nocturna": {"acierto_linea_base": 0.56, "ic_supera_linea_base": False},
    }
    salida_gha = tmp_path / "github-output"
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setattr(semanal, "cargar_datos_postgres", lambda _url: datos)
    monkeypatch.setattr(semanal, "ejecutar_seleccion", lambda _datos, _desde: ({}, selecciones))
    monkeypatch.setattr(
        semanal, "escribir_informe", lambda ruta, *_args, **_kwargs: ruta.write_text("informe")
    )
    monkeypatch.setenv("GITHUB_OUTPUT", str(salida_gha))

    assert semanal.ejecutar(tmp_path / "informe-backtest.md") == 0

    with conexion_integracion.cursor() as cursor:
        cursor.execute("select clave, datos, datos_hasta from seleccion_produccion order by clave")
        filas = cursor.fetchall()
        cursor.execute("select estado, registros from ejecucion_pipeline where tarea = 'reentrenamiento'")
        ejecucion = cursor.fetchone()
    assert filas == [
        ("es_proxy:nocturna", selecciones["es_proxy:nocturna"], date(2026, 12, 11)),
        ("voo:premarket", selecciones["voo:premarket"], date(2026, 12, 10)),
    ]
    assert ejecucion == ("ok", 2)
    assert salida_gha.read_text() == "modelo_supera=true\nclaves_modelo_supera=voo:premarket\n"
