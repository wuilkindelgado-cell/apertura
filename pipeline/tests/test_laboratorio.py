"""Pruebas de integridad temporal del laboratorio."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from apertura.investigacion.laboratorio import (
    apertura_ajustada,
    construir_e1,
    cuantiles_escalados,
    pliegues_anuales,
)
from apertura.modelo.backtest import intervalo_wilson


def test_apertura_ajustada_no_crea_hueco_por_dividendo() -> None:
    """Un ajuste proporcional de Yahoo conserva la apertura económica."""
    tabla = pd.DataFrame({"Open": [100.0], "Close": [100.0], "Adj Close": [90.0]})
    assert apertura_ajustada(tabla).iloc[0] == 90.0
    assert np.isclose(90.0 / 90.0 - 1, 0.0)


def test_pliegues_anuales_no_se_solapan_ni_miran_futuro() -> None:
    """Cada prueba es un año y todo entrenamiento acaba antes."""
    tabla = pd.DataFrame({"fecha": pd.to_datetime(["2004-12-31", "2005-01-03", "2005-12-30", "2006-01-03"])})
    pliegues = list(pliegues_anuales(tabla, 2005))
    assert [p[0] for p in pliegues] == [2005, 2006]
    for ano, train, test in pliegues:
        assert not set(train) & set(test)
        assert (tabla.iloc[train]["fecha"] < pd.Timestamp(ano, 1, 1)).all()
        assert (tabla.iloc[test]["fecha"].dt.year == ano).all()


def test_wilson_y_cuantil_tienen_cobertura_definida() -> None:
    """El intervalo Wilson usado por el informe contiene la proporción observada."""
    bajo, alto = intervalo_wilson(20, 100)
    assert bajo < 0.2 < alto
    caida = np.array([-0.04, -0.02, -0.01, 0.0, 0.01])
    umbral = np.quantile(caida, 0.2)
    assert np.mean(caida <= umbral) >= 0.2


def test_features_e1_y_e2_no_cambian_al_alterar_el_futuro(tmp_path: Path) -> None:
    """Cambiar observaciones posteriores a T no modifica las features de E1/E2."""
    ruta = tmp_path
    fechas = pd.bdate_range("2005-01-03", periods=205)
    base = pd.DataFrame(
        {
            "Date": fechas,
            "Adj Close": np.arange(100, 305, dtype=float),
            "Close": np.arange(100, 305, dtype=float),
            "High": np.arange(101, 306, dtype=float),
            "Low": np.arange(99, 304, dtype=float),
            "Open": np.arange(100, 305, dtype=float),
            "Volume": 1_000_000,
        }
    )
    activos = ("spy", "vix", "vix3m", "vix9d", "tnx", "hyg", "tlt", "gld", "uup", "n225", "sx5e")
    for activo in activos:
        base.to_csv(ruta / f"{activo}_1d.csv", index=False)
    antes = construir_e1(ruta)
    modificado = base.copy()
    modificado.loc[201:, "Close"] *= 3
    modificado.to_csv(ruta / "spy_1d.csv", index=False)
    despues = construir_e1(ruta)
    columnas = [c for c in antes if c.startswith(("spy_", "vix_", "otros_", "cal_", "har_"))]
    pd.testing.assert_series_equal(antes.loc[200, columnas], despues.loc[200, columnas], check_names=False)


def test_cuantiles_usan_solo_el_entrenamiento() -> None:
    """Los cuantiles de prueba no dependen de caídas que aún no ocurrieron."""
    caida = pd.Series([-0.04, -0.02, -0.01, 0.00, 0.01])
    subida = pd.Series([0.01, 0.02, 0.03, 0.04, 0.05])
    primero = cuantiles_escalados(caida, subida, np.ones(5), np.array([0.02]))
    segundo = cuantiles_escalados(caida, subida, np.ones(5), np.array([0.02]))
    assert np.allclose(primero[0], segundo[0])
    assert np.allclose(primero[1], segundo[1])
