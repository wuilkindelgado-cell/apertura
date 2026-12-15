"""Pruebas de integridad temporal del backtest intradía."""

import numpy as np
import pandas as pd

from apertura.modelo.intradia import (
    backtest_walk_forward,
    construir_dataset,
    generar_pliegues_mensuales,
)


def _horario_voo(fechas: list[str]) -> pd.DataFrame:
    filas = []
    for numero, fecha in enumerate(fechas):
        for barra, hora in enumerate(("09:30", "10:30", "11:30", "12:30", "13:30", "14:30", "15:30")):
            apertura = 100 + numero * 10 + barra
            filas.append((f"{fecha} {hora}", apertura, apertura + 2, apertura - 1, apertura + 1, 100 + barra))
    datos = pd.DataFrame(filas, columns=["hora", "Open", "High", "Low", "Close", "Volume"])
    datos.index = pd.DatetimeIndex(datos.pop("hora"), tz="America/New_York")
    return datos


def _horario_externo(fechas: list[str], nivel: float) -> pd.DataFrame:
    filas = []
    for numero, fecha in enumerate(fechas):
        for hora in range(24):
            precio = nivel + numero + hora / 10
            filas.append((f"{fecha} {hora:02}:00", precio, precio + 1, precio - 1, precio + 0.2, 10))
    datos = pd.DataFrame(filas, columns=["hora", "Open", "High", "Low", "Close", "Volume"])
    datos.index = pd.DatetimeIndex(datos.pop("hora"), tz="America/New_York")
    return datos


def _datos_tres_dias() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    fechas = ["2024-01-02", "2024-01-03", "2024-01-04"]
    return _horario_voo(fechas), _horario_externo(fechas, 5_000), _horario_externo(fechas, 15)


def test_no_usa_barras_posteriores_al_corte() -> None:
    """Cambiar una barra aún futura no altera las características ya disponibles."""
    voo, es, vix = _datos_tres_dias()
    original = construir_dataset(voo, es, vix)
    alterado = voo.copy()
    instante_futuro = pd.Timestamp("2024-01-04 12:30", tz="America/New_York")
    alterado.loc[instante_futuro, ["Open", "High", "Low", "Close", "Volume"]] *= 100
    modificado = construir_dataset(alterado, es, vix)
    filtro = (original["fecha"] == pd.Timestamp("2024-01-04")) & (original["corte"] == "10:30")
    caracteristicas = [
        columna
        for columna in original
        if columna not in {"fecha", "corte", "sube_al_cierre", "ret_hasta_cierre"}
    ]
    np.testing.assert_allclose(
        original.loc[filtro, caracteristicas].to_numpy(dtype=float),
        modificado.loc[filtro, caracteristicas].to_numpy(dtype=float),
        equal_nan=True,
    )


def test_objetivo_es_el_cierre_de_las_1600() -> None:
    """La etiqueta compara el precio de corte contra la barra final de 15:30."""
    voo, es, vix = _datos_tres_dias()
    voo.loc[pd.Timestamp("2024-01-04 15:30", tz="America/New_York"), "Close"] = 1
    datos = construir_dataset(voo, es, vix)
    fila = datos.loc[(datos["fecha"] == pd.Timestamp("2024-01-04")) & (datos["corte"] == "15:30")].iloc[0]
    assert fila["sube_al_cierre"] == 0
    assert fila["ret_hasta_cierre"] < 0


def test_pliegues_no_entrenan_con_fechas_del_mes_probado() -> None:
    """Cada índice de entrenamiento queda estrictamente antes del primer día de prueba."""
    fechas = pd.bdate_range("2023-01-02", periods=280)
    datos = pd.DataFrame({"fecha": fechas, "corte": "10:30", "sube_al_cierre": 1})
    for pliegue in generar_pliegues_mensuales(datos, inicio_prueba_dias=20):
        entrenamiento = pd.to_datetime(datos.iloc[pliegue.entrenamiento]["fecha"])
        prueba = pd.to_datetime(datos.iloc[pliegue.prueba]["fecha"])
        assert entrenamiento.max() < prueba.min()
        assert entrenamiento.max() < pliegue.inicio_prueba


def test_base_momentum_usa_retorno_desde_apertura() -> None:
    """Momentum vale uno solamente cuando el retorno desde apertura es positivo."""
    datos = pd.DataFrame(
        {
            "fecha": pd.to_datetime(["2024-01-30", "2024-01-31", "2024-02-01", "2024-02-02"]),
            "corte": "10:30",
            "ret_desde_apertura": [-0.01, 0.01, 0.02, -0.02],
            "vix_nivel": [15.0, 16.0, 15.5, 16.5],
            "sube_al_cierre": [0, 1, 1, 0],
            "ret_hasta_cierre": [-0.01, 0.01, 0.01, -0.01],
        }
    )
    predicciones = backtest_walk_forward(datos, inicio_prueba_dias=2)
    assert predicciones["momentum"].tolist() == [1, 0]
    assert predicciones["reversion"].tolist() == [0, 1]
