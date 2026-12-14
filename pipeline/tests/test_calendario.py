"""Pruebas de los parsers puros de calendarios económicos."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from apertura.fuentes.calendario import (
    parsear_bea,
    parsear_bls_ics,
    parsear_fomc,
    parsear_subastas_anunciadas,
)

FIXTURES = Path(__file__).parent / "fixtures"
NUEVA_YORK = ZoneInfo("America/New_York")


def test_parsear_fomc_usa_el_segundo_dia_a_las_1400_et() -> None:
    html = (FIXTURES / "fomc_calendario.html").read_text(encoding="utf-8")

    resultado = parsear_fomc(html, 2026)

    assert len(resultado) == 16
    assert datetime(2026, 1, 28, 14, tzinfo=NUEVA_YORK) in set(resultado["fecha_hora"])
    assert datetime(2027, 1, 27, 14, tzinfo=NUEVA_YORK) in set(resultado["fecha_hora"])
    assert set(resultado["tipo"]) == {"fomc"}
    assert set(resultado["importancia"]) == {3}


def test_parsear_bls_filtra_eventos_y_conserva_zona_horaria() -> None:
    ics = (FIXTURES / "bls_calendario.ics").read_text(encoding="utf-8")

    resultado = parsear_bls_ics(ics)

    assert set(resultado["nombre"]) == {
        "IPC (inflación) EE. UU.",
        "Informe de empleo EE. UU.",
        "IPP EE. UU.",
        "Ofertas de empleo JOLTS EE. UU.",
    }
    empleo = resultado.loc[resultado["tipo"] == "empleo"].iloc[0]
    assert empleo["fecha_hora"] == datetime(2025, 1, 10, 8, 30, tzinfo=NUEVA_YORK)
    assert empleo["fecha_hora"].tzinfo is not None
    assert "State Job Openings and Labor Turnover" not in set(resultado["nombre"])


def test_parsear_bea_solo_incluye_pib_y_pce_en_utc() -> None:
    calendario = json.loads((FIXTURES / "bea_calendario.json").read_text(encoding="utf-8"))

    resultado = parsear_bea(calendario)

    assert len(resultado) == 8
    assert set(resultado["tipo"]) == {"pib", "pce"}
    assert datetime(2026, 1, 22, 13, 30, tzinfo=ZoneInfo("UTC")) in set(resultado["fecha_hora"])
    assert set(resultado["fuente"]) == {"BEA"}


def test_parsear_subastas_anunciadas_filtra_notas_bonos_y_tips() -> None:
    registros = json.loads((FIXTURES / "treasurydirect_anunciadas.json").read_text(encoding="utf-8"))

    registros.append(
        {
            "competitiveAuctionCloseDate": "2026-11-19T00:00:00",
            "securityType": "Note",
            "securityTerm": "9-Year 8-Month",
            "inflationProtected": "Yes",
        }
    )
    resultado = parsear_subastas_anunciadas(registros)

    assert len(resultado) == 3
    assert set(resultado["nombre"]) == {
        "Subasta del Tesoro: Bond 29-Year 11-Month",
        "Subasta del Tesoro: Note 9-Year 11-Month",
        "Subasta del Tesoro: TIPS 9-Year 8-Month",
    }
    assert all(fecha.hour == 13 and fecha.tzinfo == NUEVA_YORK for fecha in resultado["fecha_hora"])
    assert set(resultado["tipo"]) == {"subasta"}
