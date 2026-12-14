from datetime import UTC, datetime
from pathlib import Path

import pytest

from apertura.fuentes.noticias import (
    FuenteNoticias,
    categoria_defecto_fuente,
    categoria_noticia,
    parsear_rss,
    relevancia_noticia,
    resumen_texto,
    url_canonica,
)

DIRECTORIO_FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize(
    ("archivo", "fuente", "titulo", "url", "publicada_en"),
    [
        (
            "rss_fed.xml",
            "Reserva Federal — comunicados",
            "Federal Reserve Board issues enforcement actions with former employee of BancFirst, "
            "former employee of Bank of Hawaii, and former employee of Frost Bank",
            "https://www.federalreserve.gov/newsevents/pressreleases/enforcement20261211a.htm",
            datetime(2026, 12, 11, 16, tzinfo=UTC),
        ),
        (
            "rss_cnbc.xml",
            "CNBC — mercados",
            "Last-minute revelation in Lisa Cook hearing: There’s no DOJ case against her",
            "https://www.cnbc.com/2026/12/14/lisa-cook-kevin-hassett-doj-investigation-fed.html",
            datetime(2026, 12, 14, 14, 21, tzinfo=UTC),
        ),
        (
            "rss_marketwatch.xml",
            "MarketWatch — principales noticias",
            "My wife and I bought a beach house in Orange County 15 years ago. Here’s why I regret it.",
            "https://www.marketwatch.com/story/my-wife-and-i-bought-a-beach-house-in-orange-county-15-years-ago-heres-why-i-regret-it-71f6c4c1?mod=mw_rss_topstories",
            datetime(2026, 12, 14, 17, 31, tzinfo=UTC),
        ),
        (
            "rss_yahoo_gspc.xml",
            "Yahoo Finance — noticias",
            "Don’t Own Nvidia? Your Retirement Account Might",
            "https://moneylion.com/trending/money/dont-own-nvidia-retirement-account-might?.tsrc=rss",
            datetime(2026, 12, 14, 17, 0, 41, tzinfo=UTC),
        ),
        (
            "rss_casablanca.xml",
            "Casa Blanca — noticias",
            "Presidential Message on the 390th Birthday of the National Guard",
            "https://www.whitehouse.gov/briefings-statements/2026/12/presidential-message-on-the-390th-birthday-of-the-national-guard/",
            datetime(2026, 12, 13, 21, 43, 23, tzinfo=UTC),
        ),
    ],
)
def test_parsear_fixtures_reales(archivo, fuente, titulo, url, publicada_en) -> None:
    noticias = parsear_rss(
        (DIRECTORIO_FIXTURES / archivo).read_text(encoding="utf-8"),
        FuenteNoticias(1, fuente, "https://ejemplo.test/rss"),
    )

    assert noticias[0]["titulo"] == titulo
    assert noticias[0]["url"] == url
    assert noticias[0]["publicada_en"] == publicada_en
    assert noticias[0]["publicada_en"].tzinfo is UTC


def test_fixture_casa_blanca_conserva_diez_items() -> None:
    noticias = parsear_rss(
        (DIRECTORIO_FIXTURES / "rss_casablanca.xml").read_text(encoding="utf-8"),
        FuenteNoticias(1, "Casa Blanca — noticias", "https://ejemplo.test/rss"),
    )

    assert len(noticias) == 10


def test_url_canonica_elimina_utm_y_fragmento() -> None:
    assert url_canonica("https://ejemplo.test/a?utm_source=rss&pagina=2&utm_medium=email#inicio") == (
        "https://ejemplo.test/a?pagina=2"
    )


def test_parsear_atom_prefiere_el_enlace_alternativo() -> None:
    atom = """<?xml version="1.0"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <title>Fed policy update</title>
        <link rel="self" href="https://ejemplo.test/feed" />
        <link rel="alternate" href="https://ejemplo.test/noticia?utm_source=rss" />
        <published>2026-12-14T10:00:00Z</published>
        <summary>&lt;p&gt;Markets react.&lt;/p&gt;</summary>
      </entry>
    </feed>"""

    noticias = parsear_rss(atom, FuenteNoticias(1, "Fed", "https://ejemplo.test/feed"))

    assert noticias[0]["url"] == "https://ejemplo.test/noticia"
    assert noticias[0]["categoria"] == "fed"


def test_resumen_texto_elimina_html_y_limita_longitud() -> None:
    assert resumen_texto("<p>Uno &amp; <strong>dos</strong></p>") == "Uno & dos"
    assert len(resumen_texto("<p>" + "x" * 600 + "</p>")) == 500


@pytest.mark.parametrize(
    ("texto", "esperada"),
    [
        ("Powell speaks after the FOMC rate hike", "fed"),
        ("White House announces executive order", "politica"),
        ("CPI inflation and payrolls surprise", "macro"),
        ("Company reports earnings and raises guidance", "empresas"),
        ("ECB watches oil prices in Europe", "global"),
    ],
)
def test_categoria_aplica_prioridad(texto, esperada) -> None:
    assert categoria_noticia(texto, "", "empresas") == esperada


def test_categoria_usa_la_fuente_como_defecto() -> None:
    assert categoria_noticia("Anuncio sin palabras clave", "", "politica") == "politica"


def test_relevancia_aumenta_por_fuente_y_mercado() -> None:
    assert relevancia_noticia("Actualización", "", "fed") > relevancia_noticia(
        "Actualización", "", "empresas"
    )
    assert relevancia_noticia("Wall Street market update", "", "empresas") > relevancia_noticia(
        "Actualización", "", "empresas"
    )


def test_categoria_usa_palabras_completas() -> None:
    # Antes "fed" coincidía dentro de "FedEx" y "oil" dentro de "turmoil".
    assert categoria_noticia("FedEx shares jump after earnings", "", "empresas") == "empresas"
    assert categoria_noticia("Retailer stock in turmoil after CEO exit", "", "empresas") == "empresas"
    assert categoria_noticia("Fed's Musalem sees more rate hikes", "", "empresas") == "fed"
    assert categoria_noticia("India's largest airline cancels flights", "", "empresas") == "global"


def test_categoria_supera_80_por_ciento_en_titulares_etiquetados() -> None:
    # Conjunto "prueba": titulares reales etiquetados a mano que NO se usaron para ajustar las reglas.
    import csv

    ruta = Path(__file__).parent / "fixtures" / "noticias_etiquetadas.csv"
    filas = [f for f in csv.DictReader(ruta.open(encoding="utf-8")) if f["conjunto"] == "prueba"]
    assert len(filas) >= 50
    aciertos = sum(
        categoria_noticia(f["titulo"], f["resumen"], categoria_defecto_fuente(f["fuente"])) == f["categoria"]
        for f in filas
    )
    assert aciertos / len(filas) >= 0.8
