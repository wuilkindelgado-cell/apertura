"""Descarga y normalización de calendarios económicos de fuentes oficiales."""

from __future__ import annotations

import logging
import re
import time
from datetime import date, datetime
from datetime import time as hora
from html import unescape
from typing import Any
from zoneinfo import ZoneInfo

import httpx
import pandas as pd
from bs4 import BeautifulSoup

REGISTRO = logging.getLogger(__name__)
ZONA_NUEVA_YORK = ZoneInfo("America/New_York")
ZONA_UTC = ZoneInfo("UTC")
URL_FOMC = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
URL_BLS = "https://www.bls.gov/schedule/news_release/bls.ics"
URL_BEA = "https://apps.bea.gov/API/signup/release_dates.json"
URL_ANUNCIADAS = "https://www.treasurydirect.gov/TA_WS/securities/announced"
CABECERAS = {"User-Agent": "Mozilla/5.0 (apertura-pipeline)"}
COLUMNAS_EVENTOS = [
    "fecha_hora",
    "nombre",
    "tipo",
    "importancia",
    "previsto",
    "real",
    "anterior",
    "fuente",
]
MESES = {
    "January": 1,
    "February": 2,
    "March": 3,
    "April": 4,
    "May": 5,
    "June": 6,
    "July": 7,
    "August": 8,
    "September": 9,
    "October": 10,
    "November": 11,
    "December": 12,
}


def _eventos(filas: list[dict[str, object]]) -> pd.DataFrame:
    """Construye el formato de eventos que consume la base de datos."""
    return pd.DataFrame(filas, columns=COLUMNAS_EVENTOS)


def _fila_evento(
    fecha_hora: datetime, nombre: str, tipo: str, importancia: int, fuente: str
) -> dict[str, object]:
    """Crea una fila vacía de previsiones para un evento de calendario."""
    return {
        "fecha_hora": fecha_hora,
        "nombre": nombre,
        "tipo": tipo,
        "importancia": importancia,
        "previsto": None,
        "real": None,
        "anterior": None,
        "fuente": fuente,
    }


def parsear_fomc(html: str, anio_actual: int | None = None) -> pd.DataFrame:
    """Extrae las reuniones FOMC del año indicado y el siguiente, a las 14:00 ET del último día."""
    anio_base = anio_actual or date.today().year
    anios = {anio_base, anio_base + 1}
    sopa = BeautifulSoup(html, "html.parser")
    filas: list[dict[str, object]] = []
    for panel in sopa.select(".panel"):
        encabezado = panel.select_one(".panel-heading")
        coincidencia_anio = re.search(
            r"(\d{4})\s+FOMC Meetings", encabezado.get_text(" ") if encabezado else ""
        )
        if coincidencia_anio is None or int(coincidencia_anio.group(1)) not in anios:
            continue
        anio = int(coincidencia_anio.group(1))
        for reunion in panel.select(".fomc-meeting"):
            mes = reunion.select_one(".fomc-meeting__month")
            dias = reunion.select_one(".fomc-meeting__date")
            if mes is None or dias is None:
                continue
            numero_mes = MESES.get(mes.get_text(" ", strip=True).replace("*", ""))
            numeros_dia = re.findall(r"\d+", dias.get_text(" ", strip=True))
            if numero_mes is None or not numeros_dia:
                continue
            fecha = date(anio, numero_mes, int(numeros_dia[-1]))
            filas.append(
                _fila_evento(
                    datetime.combine(fecha, hora(14), tzinfo=ZONA_NUEVA_YORK),
                    "Decisión del FOMC EE. UU.",
                    "fomc",
                    3,
                    "Reserva Federal",
                )
            )
    return _eventos(filas).drop_duplicates(subset=["fecha_hora", "nombre"]).reset_index(drop=True)


def _lineas_ics(texto: str) -> list[str]:
    """Despliega las líneas continuadas que permite el formato ICS."""
    lineas: list[str] = []
    for linea in texto.replace("\r\n", "\n").split("\n"):
        if linea.startswith((" ", "\t")) and lineas:
            lineas[-1] += linea[1:]
        else:
            lineas.append(linea)
    return lineas


def parsear_bls_ics(texto: str) -> pd.DataFrame:
    """Filtra del ICS de BLS los cuatro comunicados con mayor utilidad para Apertura."""
    clasificacion = {
        "Consumer Price Index": ("IPC (inflación) EE. UU.", "cpi", 3),
        "Employment Situation": ("Informe de empleo EE. UU.", "empleo", 3),
        "Producer Price Index": ("IPP EE. UU.", "ppi", 2),
        "Job Openings and Labor Turnover Survey": ("Ofertas de empleo JOLTS EE. UU.", "otro", 2),
    }
    filas: list[dict[str, object]] = []
    bloque: dict[str, str] | None = None
    for linea in _lineas_ics(texto):
        if linea == "BEGIN:VEVENT":
            bloque = {}
        elif linea == "END:VEVENT":
            if bloque is None:
                continue
            resumen = unescape(bloque.get("SUMMARY", "").replace("\\,", ","))
            if resumen in clasificacion and "DTSTART" in bloque:
                fecha_hora = datetime.strptime(bloque["DTSTART"], "%Y%m%dT%H%M%S").replace(
                    tzinfo=ZONA_NUEVA_YORK
                )
                nombre, tipo, importancia = clasificacion[resumen]
                filas.append(_fila_evento(fecha_hora, nombre, tipo, importancia, "BLS"))
            bloque = None
        elif bloque is not None and ":" in linea:
            clave, valor = linea.split(":", 1)
            bloque[clave.split(";", 1)[0]] = valor
    return _eventos(filas).drop_duplicates(subset=["fecha_hora", "nombre"]).reset_index(drop=True)


def parsear_bea(calendario: dict[str, Any]) -> pd.DataFrame:
    """Filtra las publicaciones de PIB y PCE del calendario JSON de BEA, que ya usa UTC."""
    clasificacion = {
        "Gross Domestic Product": ("PIB de EE. UU.", "pib", 3),
        "Personal Income and Outlays": ("Ingresos y gastos personales (PCE) EE. UU.", "pce", 3),
    }
    filas: list[dict[str, object]] = []
    for clave, (nombre, tipo, importancia) in clasificacion.items():
        for fecha_texto in calendario.get(clave, {}).get("release_dates", []):
            fecha_hora = datetime.fromisoformat(fecha_texto.replace("Z", "+00:00"))
            if fecha_hora.tzinfo is None:
                fecha_hora = fecha_hora.replace(tzinfo=ZONA_UTC)
            filas.append(_fila_evento(fecha_hora, nombre, tipo, importancia, "BEA"))
    return _eventos(filas).drop_duplicates(subset=["fecha_hora", "nombre"]).reset_index(drop=True)


def _es_anuncio_relevante(registro: dict[str, Any]) -> bool:
    """Decide si una emisión anunciada es un 10/30 años nominal o un TIPS."""
    if str(registro.get("inflationProtected", "")).lower() == "yes":
        return True
    tipo = str(registro.get("securityType", "")).lower()
    plazo = str(registro.get("securityTerm", "")).lower()
    return tipo in {"note", "bond"} and (
        plazo.startswith("10-year")
        or plazo.startswith("9-year 11-month")
        or plazo.startswith("30-year")
        or plazo.startswith("29-year 11-month")
    )


def parsear_subastas_anunciadas(registros: list[dict[str, Any]]) -> pd.DataFrame:
    """Convierte anuncios relevantes del Tesoro en eventos previstos para las 13:00 ET."""
    filas: list[dict[str, object]] = []
    for registro in registros:
        if not _es_anuncio_relevante(registro):
            continue
        fecha_texto = registro.get("competitiveAuctionCloseDate")
        if not fecha_texto:
            continue
        fecha = datetime.fromisoformat(str(fecha_texto).replace("Z", "+00:00")).date()
        etiqueta = (
            "TIPS"
            if str(registro.get("inflationProtected", "")).lower() == "yes"
            else registro.get("securityType", "valor")
        )
        plazo = registro.get("securityTerm", "")
        filas.append(
            _fila_evento(
                datetime.combine(fecha, hora(13), tzinfo=ZONA_NUEVA_YORK),
                f"Subasta del Tesoro: {etiqueta} {plazo}".strip(),
                "subasta",
                2,
                "TreasuryDirect",
            )
        )
    return _eventos(filas).drop_duplicates(subset=["fecha_hora", "nombre"]).reset_index(drop=True)


def _obtener(url: str) -> httpx.Response:
    """Descarga una respuesta HTTP con identidad explícita, timeout y reintentos."""
    ultimo_error: Exception | None = None
    for intento in range(3):
        try:
            respuesta = httpx.get(url, headers=CABECERAS, timeout=30.0)
            respuesta.raise_for_status()
            return respuesta
        except httpx.HTTPError as error:
            ultimo_error = error
            if intento < 2:
                espera = 2 * (2**intento)
                REGISTRO.warning("Falló la descarga de %s; reintento en %s s: %s", url, espera, error)
                time.sleep(espera)
    raise RuntimeError(f"No se pudo descargar {url} tras 3 intentos") from ultimo_error


def descargar_fomc(anio_actual: int | None = None) -> pd.DataFrame:
    """Descarga y normaliza el calendario FOMC actual y siguiente."""
    return parsear_fomc(_obtener(URL_FOMC).text, anio_actual)


def descargar_bls() -> pd.DataFrame:
    """Descarga y filtra el calendario ICS de BLS."""
    return parsear_bls_ics(_obtener(URL_BLS).text)


def descargar_bea() -> pd.DataFrame:
    """Descarga y filtra el calendario JSON de BEA."""
    return parsear_bea(_obtener(URL_BEA).json())


def descargar_subastas_anunciadas() -> pd.DataFrame:
    """Descarga y convierte los anuncios de TreasuryDirect en eventos de subasta."""
    return parsear_subastas_anunciadas(_obtener(URL_ANUNCIADAS).json())
