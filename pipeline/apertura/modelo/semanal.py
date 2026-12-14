"""Reentrenamiento semanal y registro de la selección de producción."""

from __future__ import annotations

import argparse
import json
import logging
import os
import time as reloj
from datetime import date
from pathlib import Path

import pandas as pd

from apertura.config import url_base_datos
from apertura.db import conectar, registrar_ejecucion
from apertura.features.dataset import DatosHistoricos
from apertura.modelo.backtest import cargar_datos_postgres, ejecutar_seleccion
from apertura.modelo.reporte import escribir_informe

REGISTRO = logging.getLogger(__name__)


def _ultima_fecha_con_objetivo(datos: DatosHistoricos, clave: str) -> date | None:
    """Obtiene la última fecha que puede tener objetivo para la serie del backtest."""
    objetivo, _momento = clave.split(":", maxsplit=1)
    codigo = "VOO" if objetivo == "voo" else "SPY"
    precios = datos.precios.get(codigo, pd.DataFrame())
    if precios.empty or "fecha" not in precios:
        return None
    columnas = [columna for columna in ("fecha", "apertura") if columna in precios]
    fechas = pd.to_datetime(precios.dropna(subset=columnas)["fecha"])
    return fechas.max().date() if not fechas.empty else None


def _registrar_aviso_modelo_supera(claves: list[str]) -> None:
    if not claves:
        return
    REGISTRO.info("Modelo supera la línea base con IC 95 %%: %s", ", ".join(claves))
    salida = os.getenv("GITHUB_OUTPUT")
    if salida:
        with Path(salida).open("a", encoding="utf-8") as archivo:
            archivo.write("modelo_supera=true\n")
            archivo.write(f"claves_modelo_supera={','.join(claves)}\n")


def ejecutar(salida: Path, desde: str = "2011-01-01") -> int:
    """Recalcula, informa y guarda todas las decisiones semanales."""
    inicio = reloj.perf_counter()
    with conectar() as conn, registrar_ejecucion(conn, "reentrenamiento") as ejecucion:
        datos = cargar_datos_postgres(url_base_datos())
        resumenes, selecciones = ejecutar_seleccion(datos, desde)
        escribir_informe(salida, resumenes, reloj.perf_counter() - inicio, selecciones=selecciones)
        with conn.cursor() as cursor:
            for clave, seleccion in selecciones.items():
                cursor.execute(
                    """insert into public.seleccion_produccion (clave, datos, datos_hasta)
                       values (%s, %s::jsonb, %s)""",
                    (clave, json.dumps(seleccion), _ultima_fecha_con_objetivo(datos, clave)),
                )
        ejecucion.registros = len(selecciones)
        _registrar_aviso_modelo_supera(
            [
                clave
                for clave, seleccion in selecciones.items()
                if seleccion.get("ic_supera_linea_base") is True
            ]
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    """Ejecuta el reentrenamiento semanal y devuelve uno ante cualquier error."""
    parser = argparse.ArgumentParser(description="Reentrenamiento semanal de Apertura")
    parser.add_argument("--salida", default="informe-backtest.md")
    argumentos = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        return ejecutar(Path(argumentos.salida))
    except Exception as error:
        REGISTRO.error("El reentrenamiento semanal falló: %s", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
