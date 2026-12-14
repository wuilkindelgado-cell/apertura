"""Puntuación de sentimiento financiero con FinBERT."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

MODELO_FINBERT = "ProsusAI/finbert"
TAMANO_LOTE = 16


def cargar_clasificador() -> Callable[..., Any]:
    """Carga FinBERT solo cuando se necesita, para no exigir el grupo nlp al importar Apertura."""
    from transformers import pipeline

    return pipeline("text-classification", model=MODELO_FINBERT, device="cpu")


def puntuar(textos: list[str], clasificador: Callable[..., Any] | None = None) -> list[float]:
    """Calcula p(positive) menos p(negative), procesando como máximo dieciséis textos por lote."""
    if not textos:
        return []
    clasificador = clasificador or cargar_clasificador()
    puntuaciones: list[float] = []
    for inicio in range(0, len(textos), TAMANO_LOTE):
        lote = textos[inicio : inicio + TAMANO_LOTE]
        resultados = clasificador(lote, top_k=None, truncation=True, max_length=512)
        for resultado in resultados:
            por_etiqueta = {fila["label"].casefold(): float(fila["score"]) for fila in resultado}
            puntuaciones.append(
                max(-1.0, min(1.0, por_etiqueta.get("positive", 0.0) - por_etiqueta.get("negative", 0.0)))
            )
    return puntuaciones
