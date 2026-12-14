"""Fixtures de integración con el esquema PostgreSQL real."""

from __future__ import annotations

import os
from pathlib import Path

import psycopg
import pytest

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture
def conexion_integracion():
    """Prepara un esquema limpio o salta si no se proporcionó Postgres de pruebas."""
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL no está configurada")
    with psycopg.connect(url, autocommit=True) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "drop schema if exists public cascade; "
                "drop schema if exists auth cascade; "
                "create schema public;"
            )
            archivos = [RAIZ / "supabase" / "tests" / "00_stub_supabase.sql"]
            archivos.extend(sorted((RAIZ / "supabase" / "migrations").glob("*.sql")))
            archivos.append(RAIZ / "supabase" / "seed.sql")
            for archivo in archivos:
                cursor.execute(archivo.read_text(encoding="utf-8"))
        yield conn
