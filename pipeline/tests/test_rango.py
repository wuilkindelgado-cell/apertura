"""Pruebas del rango HAR+VIX: las características respetan el tiempo."""

import numpy as np
import pandas as pd
import pytest

from apertura.modelo.rango import ajustar, predecir_rango, preparar_historial


def _series(n: int = 560) -> tuple[pd.DataFrame, pd.DataFrame]:
    fechas = pd.bdate_range("2022-01-03", periods=n)
    indice = np.arange(n)
    apertura = 400 + indice * 0.12
    amplitud = 0.006 + (indice % 7) * 0.00035
    precios = pd.DataFrame(
        {
            "fecha": fechas,
            "apertura": apertura,
            "maximo": apertura * (1 + amplitud * 0.55),
            "minimo": apertura * (1 - amplitud * 0.45),
            "cierre": apertura * (1 + np.sin(indice) * 0.001),
        }
    )
    vix = pd.DataFrame(
        {
            "fecha": fechas,
            "apertura": 18,
            "maximo": 19,
            "minimo": 17,
            "cierre": 17 + (indice % 9) * 0.2,
        }
    )
    return precios, vix


def _prediccion_para(precios: pd.DataFrame, vix: pd.DataFrame, t: int) -> dict[str, float | str]:
    historial = preparar_historial(precios.iloc[: t + 1], vix.iloc[: t + 1])
    modelo = ajustar(historial)
    ultima = historial.iloc[-1]
    return predecir_rango(modelo, ultima, 500, 1)


def test_no_usa_datos_del_dia_siguiente_ni_posteriores() -> None:
    precios, vix = _series()
    t = 540
    original = _prediccion_para(precios, vix, t)
    alterados = precios.copy()
    alterados.loc[t + 1 :, ["apertura", "maximo", "minimo", "cierre"]] *= 50
    vix_alterado = vix.copy()
    vix_alterado.loc[t + 1 :, "cierre"] *= 4
    assert _prediccion_para(alterados, vix_alterado, t) == original


def test_cuantiles_tienen_los_signos_correctos() -> None:
    precios, vix = _series()
    prediccion = _prediccion_para(precios, vix, 540)
    assert float(prediccion["caida_p20_pct"]) <= 0
    assert float(prediccion["subida_p80_pct"]) >= 0


def test_multiplicador_escala_la_volatilidad() -> None:
    precios, vix = _series()
    historial = preparar_historial(precios, vix)
    modelo = ajustar(historial)
    fila = historial.iloc[-1]
    normal = predecir_rango(modelo, fila, 500, 1)
    evento = predecir_rango(modelo, fila, 500, 1.3)
    assert float(evento["rango_esperado_pct"]) == pytest.approx(float(normal["rango_esperado_pct"]) * 1.3)
    assert float(evento["caida_p20_pct"]) == pytest.approx(float(normal["caida_p20_pct"]) * 1.3)
    assert float(evento["subida_p80_pct"]) == pytest.approx(float(normal["subida_p80_pct"]) * 1.3)


def test_precio_de_compra_queda_entre_los_extremos() -> None:
    precios, vix = _series()
    prediccion = _prediccion_para(precios, vix, 540)
    assert float(prediccion["precio_compra"]) < float(prediccion["precio_referencia"])
    assert float(prediccion["precio_referencia"]) < float(prediccion["precio_alto"])
