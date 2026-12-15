"""Rango diario de VOO con HAR de volatilidad realizada y VIX.

La fila de una fecha ``t`` sólo contiene precios y VIX de ``t``; sus objetivos
son los de ``t + 1``.  Así la última fila disponible se puede usar en producción
sin incorporar información de la sesión que se quiere estimar.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

VERSION = "rango-har-vix-v1"
MULTIPLICADOR_EVENTO = {"fomc": 1.3, "empleo": 1.15, "pce": 1.1}
CARACTERISTICAS = ["har1", "har5", "har22", "log_vix"]


@dataclass(frozen=True)
class ModeloRango:
    """Regresión y cuantiles que se necesitan para una predicción reproducible."""

    regresion: LinearRegression
    cuantil_caida: float
    cuantil_subida: float


def _precios_diarios(datos: pd.DataFrame) -> pd.DataFrame:
    requeridas = {"fecha", "apertura", "maximo", "minimo", "cierre"}
    faltantes = requeridas - set(datos.columns)
    if faltantes:
        raise ValueError(f"Faltan columnas de precios: {', '.join(sorted(faltantes))}")
    salida = datos.loc[:, list(requeridas)].copy()
    salida["fecha"] = pd.to_datetime(salida["fecha"]).dt.normalize()
    for columna in requeridas - {"fecha"}:
        salida[columna] = pd.to_numeric(salida[columna], errors="coerce")
    return salida.sort_values("fecha").drop_duplicates("fecha", keep="last")


def preparar_historial(precios_voo: pd.DataFrame, vix: pd.DataFrame) -> pd.DataFrame:
    """Prepara HAR(t) y los objetivos de t+1, sin desplazar variables hacia atrás."""
    precios = _precios_diarios(precios_voo)
    vix_normalizado = (
        _precios_diarios(vix).loc[:, ["fecha", "cierre"]].rename(columns={"cierre": "vix_cierre"})
    )
    datos = precios.merge(vix_normalizado, on="fecha", how="left").sort_values("fecha").reset_index(drop=True)
    valido = (datos["maximo"] > datos["minimo"]) & (datos["minimo"] > 0) & (datos["apertura"] > 0)
    datos["lr"] = np.where(valido, np.log(np.log(datos["maximo"] / datos["minimo"])), np.nan)
    datos["har1"] = datos["lr"]
    datos["har5"] = datos["lr"].rolling(5, min_periods=5).mean()
    datos["har22"] = datos["lr"].rolling(22, min_periods=22).mean()
    datos["log_vix"] = np.log(datos["vix_cierre"].where(datos["vix_cierre"] > 0))
    datos["caida"] = datos["minimo"].shift(-1) / datos["apertura"].shift(-1) - 1
    datos["subida"] = datos["maximo"].shift(-1) / datos["apertura"].shift(-1) - 1
    datos["lr_siguiente"] = datos["lr"].shift(-1)
    return datos.loc[:, ["fecha", *CARACTERISTICAS, "caida", "subida", "lr_siguiente"]]


def ajustar(historial: pd.DataFrame) -> ModeloRango:
    """Ajusta HAR y calibra las colas respecto de la volatilidad que predice."""
    datos = historial.dropna(subset=[*CARACTERISTICAS, "caida", "subida", "lr_siguiente"]).copy()
    if len(datos) < 500:
        raise ValueError(f"El modelo de rango necesita al menos 500 días completos; hay {len(datos)}")
    regresion = LinearRegression().fit(datos[CARACTERISTICAS], datos["lr_siguiente"])
    volatilidad = np.exp(regresion.predict(datos[CARACTERISTICAS]))
    return ModeloRango(
        regresion=regresion,
        cuantil_caida=float(np.quantile(datos["caida"] / volatilidad, 0.20)),
        cuantil_subida=float(np.quantile(datos["subida"] / volatilidad, 0.80)),
    )


def predecir_rango(
    modelo: ModeloRango,
    ultima_fila: pd.Series,
    precio_referencia: float,
    multiplicador: float = 1.0,
) -> dict[str, float | str]:
    """Convierte volatilidad y cuantiles relativos a los campos de prediccion_rango."""
    if precio_referencia <= 0:
        raise ValueError("El precio de referencia debe ser mayor que cero")
    if multiplicador <= 0:
        raise ValueError("El multiplicador del evento debe ser mayor que cero")
    caracteristicas = ultima_fila[CARACTERISTICAS].to_frame().T.astype(float)
    if not np.isfinite(caracteristicas.to_numpy()).all():
        raise ValueError("Faltan características recientes para predecir el rango")
    volatilidad = float(np.exp(modelo.regresion.predict(caracteristicas)[0]) * multiplicador)
    caida = min(0.0, modelo.cuantil_caida * volatilidad) * 100
    subida = max(0.0, modelo.cuantil_subida * volatilidad) * 100
    return {
        "version": VERSION,
        "precio_referencia": float(precio_referencia),
        "rango_esperado_pct": volatilidad * 100,
        "caida_p20_pct": caida,
        "subida_p80_pct": subida,
        "precio_compra": float(precio_referencia * (1 + caida / 100)),
        "precio_bajo": float(precio_referencia * (1 + caida / 100)),
        "precio_alto": float(precio_referencia * (1 + subida / 100)),
    }
