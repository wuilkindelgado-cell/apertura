import httpx

from apertura.nlp.analisis import _analizar_lote, analisis_por_reglas

NOTICIAS = [
    {
        "id": 1,
        "titulo": "Fed signals a rate cut after cooling inflation",
        "categoria": "fed",
        "fuente": "CNBC",
    },
    {"id": 2, "titulo": "Nvidia beats estimates as shares rally", "categoria": "empresas", "fuente": "Yahoo"},
]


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
