"""Configuración compartida del pipeline."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ_REPOSITORIO = Path(__file__).resolve().parents[2]


def cargar_entorno() -> None:
    """Carga el archivo .env situado en la raíz del repositorio, si existe."""
    load_dotenv(RAIZ_REPOSITORIO / ".env")


def url_base_datos() -> str:
    """Devuelve DATABASE_URL o explica claramente cómo configurarla."""
    cargar_entorno()
    url = os.getenv("DATABASE_URL")
    if not url:
        mensaje = "Falta DATABASE_URL. Defínela en el .env de la raíz del repositorio o en el entorno."
        raise RuntimeError(mensaje)
    return url
