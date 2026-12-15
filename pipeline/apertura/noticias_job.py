"""Trabajo frecuente de ingesta, análisis y avisos de noticias."""

from __future__ import annotations

import logging

from apertura.avisos import avisar_noticias_importantes
from apertura.db import conectar, registrar_ejecucion
from apertura.ingesta import ejecutar_noticias
from apertura.nlp.analisis import analizar_pendientes

REGISTRO = logging.getLogger(__name__)


def main() -> int:
    """Ejecuta el ciclo completo de noticias y deja una sola ejecución auditable."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        with conectar() as conn, registrar_ejecucion(conn, "noticias") as ejecucion:
            ejecucion.registros = ejecutar_noticias(conn, registrar=False)
            ejecucion.registros += analizar_pendientes(conn)
            ejecucion.registros += avisar_noticias_importantes(conn)
    except Exception as error:
        REGISTRO.error("El trabajo de noticias falló: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
