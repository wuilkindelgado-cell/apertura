import pytest

from apertura.nlp import sentimiento


def test_puntuar_usa_todas_las_etiquetas_y_lotes(monkeypatch) -> None:
    llamadas: list[tuple[list[str], dict[str, object]]] = []

    class ClasificadorFalso:
        def __call__(self, textos, **opciones):
            llamadas.append((textos, opciones))
            return [
                [
                    {"label": "positive", "score": 0.8},
                    {"label": "neutral", "score": 0.1},
                    {"label": "negative", "score": 0.1},
                ]
                for _ in textos
            ]

    monkeypatch.setattr(sentimiento, "cargar_clasificador", lambda: ClasificadorFalso())

    assert sentimiento.puntuar(["noticia"] * 17) == [pytest.approx(0.7)] * 17
    assert [len(textos) for textos, _ in llamadas] == [16, 1]
    assert llamadas[0][1] == {"top_k": None, "truncation": True, "max_length": 512}


@pytest.mark.nlp
def test_finbert_real_si_esta_disponible() -> None:
    pytest.importorskip("transformers")
    try:
        puntuacion = sentimiento.puntuar(["The company reported strong earnings growth."])[0]
    except OSError as error:
        pytest.skip(f"FinBERT no está en la caché local: {error}")

    assert -1.0 <= puntuacion <= 1.0
