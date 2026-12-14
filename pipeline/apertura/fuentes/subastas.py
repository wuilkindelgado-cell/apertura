"""Descarga y normalización de resultados de subastas del Tesoro de EE. UU."""

from __future__ import annotations

import logging
import time
from datetime import date, timedelta
from typing import Any

import httpx
import pandas as pd

REGISTRO = logging.getLogger(__name__)
URL_SUBASTADAS = "https://www.treasurydirect.gov/TA_WS/securities/auctioned"
URL_FISCAL_DATA = (
    "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query"
)
COLUMNAS_SUBASTAS = [
    "fecha",
    "tipo",
    "plazo",
    "monto_ofrecido",
    "tasa_alta",
    "bid_to_cover",
    "pct_indirectos",
    "cusip",
]
CABECERAS = {"User-Agent": "Mozilla/5.0 (apertura-pipeline)"}


def _numero(valor: object) -> float | None:
    """Convierte los números de las APIs y sus nulos textuales a valores Python."""
    if valor is None or str(valor).strip().lower() in {"", "null", "none"}:
        return None
    try:
        return float(str(valor).replace(",", ""))
    except ValueError:
        return None


def _fecha(valor: object) -> date | None:
    """Extrae la fecha de una cadena ISO que puede incluir hora."""
    if valor is None or str(valor).strip().lower() in {"", "null", "none"}:
        return None
    fecha = pd.to_datetime(valor, errors="coerce")
    return fecha.date() if pd.notna(fecha) else None


def _tipo(tipo: object, protegido: object, flotante: object) -> str:
    """Clasifica el instrumento con las categorías del modelo de datos."""
    if str(protegido).strip().lower() == "yes":
        return "TIPS"
    if str(flotante).strip().lower() == "yes":
        return "FRN"
    return {"bill": "bill", "note": "note", "bond": "bond"}.get(str(tipo).lower(), str(tipo))


def _porcentaje_indirectos(indirectos: float | None, total: float | None) -> float | None:
    """Calcula el porcentaje adjudicado a postores indirectos cuando hay denominador."""
    if indirectos is None or total is None or total == 0:
        return None
    return round(indirectos / total * 100, 6)


def _dataframe(filas: list[dict[str, object]]) -> pd.DataFrame:
    """Construye un DataFrame estable, aun cuando la fuente no tenga resultados."""
    return pd.DataFrame(filas, columns=COLUMNAS_SUBASTAS)


def parsear_treasurydirect_subastadas(registros: list[dict[str, Any]]) -> pd.DataFrame:
    """Normaliza subastas con resultado de TreasuryDirect y excluye las incompletas."""
    filas: list[dict[str, object]] = []
    for registro in registros:
        bid_to_cover = _numero(registro.get("bidToCoverRatio"))
        if bid_to_cover is None:
            continue
        tipo = _tipo(
            registro.get("securityType"),
            registro.get("inflationProtected"),
            registro.get("floatingRate"),
        )
        indirectos = _numero(registro.get("indirectBiddersCompetitiveParAwarded"))
        indirectos_no_competitivos = _numero(registro.get("indirectBiddersNoncompetitiveParAwarded"))
        if indirectos is not None and indirectos_no_competitivos is not None:
            indirectos += indirectos_no_competitivos
        filas.append(
            {
                "fecha": _fecha(registro.get("competitiveAuctionCloseDate")),
                "tipo": tipo,
                "plazo": registro.get("securityTerm") or None,
                "monto_ofrecido": _numero(registro.get("offeringAmount")),
                "tasa_alta": _numero(
                    registro.get("investmentRate")
                    if tipo == "bill"
                    else registro.get("highYield") or registro.get("highDiscountMargin")
                ),
                "bid_to_cover": bid_to_cover,
                "pct_indirectos": _porcentaje_indirectos(
                    indirectos,
                    _numero(registro.get("totalParAwardedInsideOfOfferingAmount")),
                ),
                "cusip": registro.get("cusip") or None,
            }
        )
    return _dataframe(filas).dropna(subset=["fecha", "cusip"]).reset_index(drop=True)


def parsear_fiscal_data(registros: list[dict[str, Any]]) -> pd.DataFrame:
    """Normaliza los resultados históricos de Fiscal Data y descarta los aún no publicados."""
    filas: list[dict[str, object]] = []
    for registro in registros:
        bid_to_cover = _numero(registro.get("bid_to_cover_ratio"))
        if bid_to_cover is None:
            continue
        tipo = _tipo(
            registro.get("security_type"),
            registro.get("inflation_index_security"),
            registro.get("floating_rate"),
        )
        filas.append(
            {
                "fecha": _fecha(registro.get("auction_date")),
                "tipo": tipo,
                "plazo": registro.get("security_term") or None,
                "monto_ofrecido": _numero(registro.get("offering_amt")),
                "tasa_alta": _numero(
                    registro.get("high_investment_rate")
                    if tipo == "bill"
                    else registro.get("high_yield") or registro.get("high_discnt_margin")
                ),
                "bid_to_cover": bid_to_cover,
                "pct_indirectos": _porcentaje_indirectos(
                    _numero(registro.get("indirect_bidder_accepted")),
                    _numero(registro.get("total_accepted")),
                ),
                "cusip": registro.get("cusip") or None,
            }
        )
    return _dataframe(filas).dropna(subset=["fecha", "cusip"]).reset_index(drop=True)


def _obtener_json(url: str, params: dict[str, str] | None = None) -> Any:
    """Descarga JSON con cabecera identificable, timeout y tres intentos."""
    ultimo_error: Exception | None = None
    for intento in range(3):
        try:
            respuesta = httpx.get(url, params=params, headers=CABECERAS, timeout=30.0)
            respuesta.raise_for_status()
            return respuesta.json()
        except (httpx.HTTPError, ValueError) as error:
            ultimo_error = error
            if intento < 2:
                espera = 2 * (2**intento)
                REGISTRO.warning("Falló la descarga de %s; reintento en %s s: %s", url, espera, error)
                time.sleep(espera)
    raise RuntimeError(f"No se pudo descargar {url} tras 3 intentos") from ultimo_error


def descargar_recientes(dias: int) -> pd.DataFrame:
    """Descarga los resultados recientes de TreasuryDirect y conserva los últimos días indicados."""
    registros = _obtener_json(URL_SUBASTADAS, {"format": "json"})
    desde = date.today() - timedelta(days=dias)
    datos = parsear_treasurydirect_subastadas(registros)
    return datos.loc[datos["fecha"] >= desde].reset_index(drop=True)


def descargar_historico(desde: date) -> pd.DataFrame:
    """Descarga todas las páginas históricas de Fiscal Data desde una fecha inclusive."""
    # Se pide cada página por número: el "next" de Fiscal Data es un fragmento relativo, no una URL.
    registros: list[dict[str, Any]] = []
    pagina = 1
    while True:
        params = {
            "page[size]": "1000",
            "page[number]": str(pagina),
            "filter": f"auction_date:gte:{desde.isoformat()}",
        }
        respuesta = _obtener_json(URL_FISCAL_DATA, params)
        registros.extend(respuesta.get("data", []))
        total_paginas = int(respuesta.get("meta", {}).get("total-pages") or 1)
        if pagina >= total_paginas:
            break
        pagina += 1
    return parsear_fiscal_data(registros)


# Nombres breves para consumidores que identifican la fuente por su marca.
parsear_treasurydirect = parsear_treasurydirect_subastadas
parsear_fiscaldata = parsear_fiscal_data
