"""Pruebas de normalización de las dos fuentes de subastas."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from apertura.fuentes.subastas import parsear_fiscal_data, parsear_treasurydirect_subastadas

FIXTURES = Path(__file__).parent / "fixtures"


def test_parsear_treasurydirect_convierte_tipos_tasas_y_porcentaje_indirecto() -> None:
    registros = json.loads((FIXTURES / "treasurydirect_subastadas.json").read_text(encoding="utf-8"))

    resultado = parsear_treasurydirect_subastadas(registros).set_index("cusip")

    bill = resultado.loc["912797UD7"]
    assert bill["fecha"] == date(2026, 12, 14)
    assert bill["tipo"] == "bill"
    assert bill["tasa_alta"] == 4.387
    assert bill["pct_indirectos"] == pytest.approx(51.281896)
    assert resultado.loc["912810UY2", "tasa_alta"] == 5.3
    assert resultado.loc["91282CRE3", "tipo"] == "TIPS"
    assert resultado.loc["91282CRS2", "tipo"] == "FRN"


def test_parsear_fiscal_descarta_nulos_y_usa_tasa_de_inversion_en_bills() -> None:
    contenido = json.loads((FIXTURES / "fiscaldata_subastas.json").read_text(encoding="utf-8"))

    resultado = parsear_fiscal_data(contenido["data"]).set_index("cusip")

    assert "91282CRR4" not in resultado.index
    bill = resultado.loc["912797WF0"]
    assert bill["fecha"] == date(2026, 10, 15)
    assert bill["tasa_alta"] == 4.132
    assert bill["pct_indirectos"] == pytest.approx(42.732135)
    assert resultado.loc["912810UW6", "tipo"] == "bond"
    assert resultado.loc["912810UW6", "tasa_alta"] == 5.618


def test_descargar_historico_recorre_todas_las_paginas(monkeypatch):
    """Pide page[number]=1..N según meta.total-pages y junta los registros."""
    from apertura.fuentes import subastas

    paginas_pedidas = []

    def falso_obtener_json(url, params):
        paginas_pedidas.append(params["page[number]"])
        return {"data": [], "meta": {"total-pages": 3}, "links": {"next": "&page%5Bnumber%5D=2"}}

    monkeypatch.setattr(subastas, "_obtener_json", falso_obtener_json)
    subastas.descargar_historico(date(2015, 1, 1))
    assert paginas_pedidas == ["1", "2", "3"]
