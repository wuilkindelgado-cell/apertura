"""Descarga y normalización de noticias RSS y Atom."""

from __future__ import annotations

import html
import logging
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

REGISTRO = logging.getLogger(__name__)
ENCABEZADOS = {"User-Agent": "Mozilla/5.0 (apertura-pipeline)"}


@dataclass(frozen=True)
class FuenteNoticias:
    """Fuente RSS habilitada en la base de datos."""

    id: int
    nombre: str
    url: str


class _ExtractorTexto(HTMLParser):
    """Extrae texto visible de un fragmento HTML sin dependencias externas."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.partes: list[str] = []

    def handle_data(self, datos: str) -> None:
        self.partes.append(datos)


def _nombre_local(etiqueta: str) -> str:
    """Devuelve el nombre XML sin espacio de nombres."""
    return etiqueta.rsplit("}", 1)[-1]


def _hijo(elemento: ET.Element, nombre: str) -> ET.Element | None:
    """Busca el primer hijo directo por su nombre local."""
    return next((hijo for hijo in elemento if _nombre_local(hijo.tag) == nombre), None)


def _texto(elemento: ET.Element | None) -> str:
    """Obtiene el texto de un elemento XML o una cadena vacía."""
    return "" if elemento is None else "".join(elemento.itertext()).strip()


def _url_entrada(entrada: ET.Element) -> str:
    """Elige el enlace alternativo de Atom o el enlace textual de RSS."""
    enlaces = [hijo for hijo in entrada if _nombre_local(hijo.tag) == "link"]
    enlace = next(
        (hijo for hijo in enlaces if hijo.attrib.get("rel", "alternate") == "alternate"),
        enlaces[0] if enlaces else None,
    )
    return "" if enlace is None else enlace.attrib.get("href", _texto(enlace))


def url_canonica(url: str) -> str:
    """Elimina etiquetas UTM y fragmentos sin alterar los demás parámetros."""
    partes = urlsplit(url.strip())
    consulta = [
        (clave, valor)
        for clave, valor in parse_qsl(partes.query, keep_blank_values=True)
        if not clave.lower().startswith("utm_")
    ]
    return urlunsplit((partes.scheme, partes.netloc, partes.path, urlencode(consulta, doseq=True), ""))


def fecha_utc(valor: str) -> datetime:
    """Convierte una fecha RSS RFC 822 o Atom ISO a UTC con zona horaria."""
    try:
        fecha = parsedate_to_datetime(valor)
    except (TypeError, ValueError):
        try:
            fecha = datetime.fromisoformat(valor.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError(f"Fecha RSS o Atom inválida: {valor!r}") from error
    if fecha.tzinfo is None:
        fecha = fecha.replace(tzinfo=UTC)
    return fecha.astimezone(UTC)


def resumen_texto(valor: str) -> str:
    """Convierte HTML a texto plano, compacto y de hasta 500 caracteres."""
    extractor = _ExtractorTexto()
    extractor.feed(html.unescape(valor))
    extractor.close()
    return " ".join(" ".join(extractor.partes).split())[:500]


def categoria_noticia(titulo: str, resumen: str, categoria_defecto: str) -> str:
    """Clasifica por palabras clave, respetando la prioridad definida para Apertura."""
    texto = f"{titulo} {resumen}".casefold()
    reglas = (
        ("fed", ("fed", "fomc", "powell", "rate cut", "rate hike", "monetary policy")),
        (
            "politica",
            (
                "white house",
                "congress",
                "senate",
                "tariff",
                "executive order",
                "election",
                "shutdown",
                "trump",
            ),
        ),
        ("macro", ("inflation", "cpi", "pce", "jobs", "payrolls", "gdp", "unemployment", "treasury yields")),
        ("empresas", ("earnings", "revenue", "guidance", "ipo", "merger")),
        ("global", ("china", "europe", "ecb", "japan", "boj", "oil", "opec")),
    )
    return next(
        (categoria for categoria, palabras in reglas if any(palabra in texto for palabra in palabras)),
        categoria_defecto,
    )


def relevancia_noticia(titulo: str, resumen: str, categoria_defecto: str) -> float:
    """Asigna una relevancia reproducible según fuente y menciones de mercado."""
    texto = f"{titulo} {resumen}".casefold()
    base = {"fed": 0.75, "politica": 0.65}.get(categoria_defecto, 0.5)
    if any(palabra in texto for palabra in ("stocks", "s&p 500", "wall street", "market", "yields")):
        base += 0.25
    if "fed" in texto or "federal reserve" in texto:
        base += 0.15
    return min(1.0, base)


def categoria_defecto_fuente(nombre: str) -> str:
    """Devuelve la categoría base asociada a cada fuente conocida."""
    nombre_normalizado = nombre.casefold()
    if (
        "reserva federal" in nombre_normalizado
        or "federal reserve" in nombre_normalizado
        or nombre_normalizado == "fed"
    ):
        return "fed"
    if "casa blanca" in nombre_normalizado or "white house" in nombre_normalizado:
        return "politica"
    return "empresas"


def parsear_rss(texto: str, fuente: FuenteNoticias) -> list[dict[str, object]]:
    """Parsea RSS 2.0 y Atom a noticias normalizadas sin acceder a la red."""
    raiz = ET.fromstring(texto)
    noticias: list[dict[str, object]] = []
    defecto = categoria_defecto_fuente(fuente.nombre)
    for entrada in raiz.iter():
        if _nombre_local(entrada.tag) not in {"item", "entry"}:
            continue
        url = _url_entrada(entrada)
        titulo = _texto(_hijo(entrada, "title"))
        fecha = (
            _texto(_hijo(entrada, "pubDate"))
            or _texto(_hijo(entrada, "published"))
            or _texto(_hijo(entrada, "updated"))
        )
        resumen = _texto(_hijo(entrada, "description")) or _texto(_hijo(entrada, "summary"))
        if not titulo or not url or not fecha:
            REGISTRO.warning("Se omitió una noticia incompleta de %s", fuente.nombre)
            continue
        try:
            publicada_en = fecha_utc(fecha)
        except ValueError as error:
            REGISTRO.warning("Se omitió una noticia de %s: %s", fuente.nombre, error)
            continue
        resumen_limpio = resumen_texto(resumen)
        noticias.append(
            {
                "fuente_id": fuente.id,
                "titulo": titulo,
                "url": url_canonica(url),
                "publicada_en": publicada_en,
                "resumen": resumen_limpio,
                "categoria": categoria_noticia(titulo, resumen_limpio, defecto),
                "sentimiento": None,
                "relevancia": relevancia_noticia(titulo, resumen_limpio, defecto),
            }
        )
    return noticias


def fuentes_rss_activas(conn) -> list[FuenteNoticias]:
    """Consulta las fuentes RSS activas, en vez de mantenerlas duplicadas en código."""
    with conn.cursor() as cursor:
        cursor.execute(
            "select id, nombre, url from public.fuente where tipo = 'rss' and activa is true order by id"
        )
        return [FuenteNoticias(*fila) for fila in cursor.fetchall()]


def descargar_fuente(fuente: FuenteNoticias) -> str:
    """Descarga una fuente con tres intentos, User-Agent y timeout de treinta segundos."""
    ultimo_error: Exception | None = None
    for intento in range(3):
        try:
            respuesta = httpx.get(fuente.url, headers=ENCABEZADOS, timeout=30.0)
            respuesta.raise_for_status()
            return respuesta.text
        except httpx.HTTPError as error:
            ultimo_error = error
            if intento < 2:
                REGISTRO.warning("Falló RSS %s; reintento %s/3: %s", fuente.nombre, intento + 2, error)
                time.sleep(2**intento)
    raise RuntimeError(f"No se pudo descargar RSS {fuente.nombre} tras 3 intentos") from ultimo_error


def descargar_noticias(conn) -> list[dict[str, object]]:
    """Descarga todas las fuentes activas y continúa si una fuente individual falla."""
    noticias: list[dict[str, object]] = []
    for fuente in fuentes_rss_activas(conn):
        try:
            noticias.extend(parsear_rss(descargar_fuente(fuente), fuente))
        except (ET.ParseError, RuntimeError, httpx.HTTPError) as error:
            REGISTRO.error("No se pudo ingerir RSS %s: %s", fuente.nombre, error)
    return noticias
