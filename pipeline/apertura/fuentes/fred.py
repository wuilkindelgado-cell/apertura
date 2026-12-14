"""Descarga de observaciones FRED sin requerir una clave de API."""

from __future__ import annotations

import logging
import time
from datetime import date
from io import StringIO

import httpx
import pandas as pd

REGISTRO = logging.getLogger(__name__)
URL_CSV_FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv"


def parsear_csv_fred(texto: str, codigo: str) -> pd.DataFrame:
    """Lee el CSV de FRED y descarta observaciones vacías o representadas por un punto."""
    datos = pd.read_csv(StringIO(texto), dtype={codigo: "string"})
    columnas = {"observation_date", codigo}
    if not columnas.issubset(datos.columns):
        raise ValueError(f"El CSV de FRED para {codigo} no tiene las columnas esperadas")
    resultado = pd.DataFrame(
        {
            "codigo": codigo,
            "fecha": pd.to_datetime(datos["observation_date"], errors="coerce").dt.date,
            "valor": pd.to_numeric(datos[codigo].replace(".", pd.NA), errors="coerce"),
        }
    )
    resultado["valor"] = resultado["valor"].round(6)
    return resultado.dropna(subset=["fecha", "valor"]).reset_index(drop=True)


def descargar_serie(codigo: str, desde: date) -> pd.DataFrame:
    """Descarga una serie FRED, con timeout de 30 s y hasta tres intentos."""
    ultimo_error: Exception | None = None
    for intento in range(3):
        try:
            respuesta = httpx.get(
                URL_CSV_FRED,
                params={"id": codigo, "cosd": desde.isoformat()},
                timeout=30.0,
            )
            respuesta.raise_for_status()
            return parsear_csv_fred(respuesta.text, codigo)
        except (httpx.HTTPError, ValueError) as error:
            ultimo_error = error
            if intento < 2:
                espera = 2 * (2**intento)
                REGISTRO.warning("Falló FRED %s; reintento en %s s: %s", codigo, espera, error)
                time.sleep(espera)
    raise RuntimeError(f"No se pudo descargar FRED {codigo} tras 3 intentos") from ultimo_error
