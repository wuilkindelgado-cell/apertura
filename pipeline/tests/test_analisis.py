import httpx
import pytest

from apertura.nlp.analisis import _analizar_lote, analisis_por_reglas, traducir_es

NOTICIAS = [
    {
        "id": 1,
        "titulo": "Fed signals a rate cut after cooling inflation",
        "categoria": "fed",
        "fuente": "CNBC",
    },
    {"id": 2, "titulo": "Nvidia beats estimates as shares rally", "categoria": "empresas", "fuente": "Yahoo"},
]


@pytest.fixture(autouse=True)
def _sin_esperas(monkeypatch):
    """Las pruebas no esperan de verdad entre reintentos de Gemini."""
    import apertura.nlp.analisis as analisis

    monkeypatch.setattr(analisis.time, "sleep", lambda _segundos: None)


def test_analiza_respuesta_json_de_gemini(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "prueba")

    def responder(solicitud: httpx.Request) -> httpx.Response:
        assert solicitud.headers["x-goog-api-key"] == "prueba"
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '[{"id": 1, "resumen_es": "La Fed apunta a recortes", '
                                    '"impacto": "sube", "importancia": 3, '
                                    '"analisis": "Tasas más bajas suelen apoyar a las acciones."}, '
                                    '{"id": 2, "resumen_es": "Nvidia supera expectativas", '
                                    '"impacto": "sube", "importancia": 2, '
                                    '"analisis": "Resultados de una megacap mejoran el ánimo."}]'
                                }
                            ]
                        }
                    }
                ]
            },
        )

    cliente = httpx.Client(transport=httpx.MockTransport(responder))
    resultado = _analizar_lote(cliente, NOTICIAS)

    assert [(fila["id"], fila["impacto"], fila["analizada_por"]) for fila in resultado] == [
        (1, "sube", "gemini"),
        (2, "sube", "gemini"),
    ]


def test_usa_reglas_si_gemini_responde_error(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "prueba")
    cliente = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(500)))

    resultado = _analizar_lote(cliente, NOTICIAS)

    assert [fila["analizada_por"] for fila in resultado] == ["reglas", "reglas"]
    assert resultado[0]["importancia"] == 3


def test_usa_modelo_respaldo_si_el_principal_responde_503(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "prueba")
    monkeypatch.setenv("GEMINI_MODELO", "principal")
    monkeypatch.setenv("GEMINI_MODELO_RESPALDO", "respaldo")
    modelos_consultados: list[str] = []

    def responder(solicitud: httpx.Request) -> httpx.Response:
        modelos_consultados.append(solicitud.url.path)
        if "principal:generateContent" in solicitud.url.path:
            return httpx.Response(503)
        assert "respaldo:generateContent" in solicitud.url.path
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '[{"id": 1, "resumen_es": "La Fed apunta a recortes", '
                                    '"impacto": "sube", "importancia": 3, "analisis": "Impacto positivo."}]'
                                }
                            ]
                        }
                    }
                ]
            },
        )

    cliente = httpx.Client(transport=httpx.MockTransport(responder))
    resultado = _analizar_lote(cliente, [NOTICIAS[0]])

    assert resultado[0]["analizada_por"] == "gemini"
    assert modelos_consultados == [
        "/v1beta/models/principal:generateContent",
        "/v1beta/models/respaldo:generateContent",
    ]


def test_403_no_prueba_el_respaldo_y_aplica_reglas(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "prueba")
    monkeypatch.setenv("GEMINI_MODELO", "principal")
    monkeypatch.setenv("GEMINI_MODELO_RESPALDO", "respaldo")
    modelos_consultados: list[str] = []

    def responder(solicitud: httpx.Request) -> httpx.Response:
        if solicitud.url.host == "generativelanguage.googleapis.com":
            modelos_consultados.append(solicitud.url.path)
            return httpx.Response(403)
        assert solicitud.url.host == "translate.googleapis.com"
        return httpx.Response(
            200, json=[[["La Fed apunta a recortes", "Fed signals a rate cut", None, None]]]
        )

    cliente = httpx.Client(transport=httpx.MockTransport(responder))
    resultado = _analizar_lote(cliente, [NOTICIAS[0]])

    assert modelos_consultados == ["/v1beta/models/principal:generateContent"]
    assert resultado[0]["analizada_por"] == "reglas"
    assert resultado[0]["resumen_es"] == "La Fed apunta a recortes"


def test_reglas_clasifican_titulares_reales_en_ingles() -> None:
    casos = [
        ("Powell says the Fed will watch inflation before its next meeting", "fed", 3, "neutral"),
        ("US payrolls report shows unemployment rose in November", "macro", 3, "neutral"),
        ("Stocks plunge as tariff threats renew fears of recession", "politica", 3, "baja"),
        ("Apple shares rally after the iPhone maker beats estimates", "empresas", 1, "sube"),
    ]

    for titulo, categoria, importancia, impacto in casos:
        resultado = analisis_por_reglas(titulo, categoria)
        assert resultado["importancia"] == importancia
        assert resultado["impacto"] == impacto
        assert resultado["analizada_por"] == "reglas"


def test_reglas_explican_el_impacto_en_lenguaje_simple() -> None:
    casos = [
        (
            "Dow, S&P 500, Nasdaq Futures Climb Overnight As Oracle Results Lift Sentiment",
            "empresas",
            "sube",
            "Positiva",
        ),
        ("Nvidia shares erase gains", "empresas", "neutral", "Efecto incierto"),
        ("Stocks fall as tariff fears grow", "politica", "baja", "Negativa"),
    ]

    for titulo, categoria, impacto, inicio in casos:
        resultado = analisis_por_reglas(titulo, categoria)
        assert resultado["impacto"] == impacto
        assert str(resultado["analisis"]).startswith(inicio)
        assert len(str(resultado["analisis"])) <= 200


def test_traducir_es_con_respuesta_y_error() -> None:
    def responder(solicitud: httpx.Request) -> httpx.Response:
        if solicitud.url.params["q"] == "Hello world":
            return httpx.Response(200, json=[[["Hola mundo", "Hello world", None, None]], None, "en"])
        return httpx.Response(500, request=solicitud)

    cliente = httpx.Client(transport=httpx.MockTransport(responder))

    assert traducir_es(cliente, ["Hello world"]) == ["Hola mundo"]
    assert traducir_es(cliente, ["error"]) == [None]


def test_reglas_traducen_titulos_sin_clave_de_gemini(monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    def responder(solicitud: httpx.Request) -> httpx.Response:
        assert solicitud.url.host == "translate.googleapis.com"
        return httpx.Response(200, json=[[["La Fed apunta a recortes", "Fed signals rate cuts", None, None]]])

    cliente = httpx.Client(transport=httpx.MockTransport(responder))
    resultado = _analizar_lote(cliente, [NOTICIAS[0]])

    assert resultado[0]["analizada_por"] == "reglas"
    assert resultado[0]["resumen_es"] == "La Fed apunta a recortes"


def test_si_todos_estan_saturados_espera_y_reintenta_el_principal(monkeypatch) -> None:
    import apertura.nlp.analisis as analisis

    monkeypatch.setenv("GEMINI_API_KEY", "prueba")
    monkeypatch.setenv("GEMINI_MODELO", "principal")
    monkeypatch.setenv("GEMINI_MODELO_RESPALDO", "respaldo")
    esperas: list[float] = []
    monkeypatch.setattr(analisis.time, "sleep", esperas.append)
    llamadas: list[str] = []

    def responder(solicitud: httpx.Request) -> httpx.Response:
        llamadas.append(solicitud.url.path)
        if len(llamadas) < 3:
            return httpx.Response(503)
        texto = '[{"id": 1, "resumen_es": "R", "impacto": "baja", "importancia": 2, "analisis": "A."}]'
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": texto}]}}]})

    cliente = httpx.Client(transport=httpx.MockTransport(responder))
    resultado = _analizar_lote(cliente, [NOTICIAS[0]])

    assert resultado[0]["analizada_por"] == "gemini"
    assert esperas == [analisis.ESPERA_REINTENTO_S]
    assert llamadas == [
        "/v1beta/models/principal:generateContent",
        "/v1beta/models/respaldo:generateContent",
        "/v1beta/models/principal:generateContent",
    ]
