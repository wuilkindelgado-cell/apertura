"""Pruebas deterministas del contrato temporal del dataset y el backtest."""

from __future__ import annotations

import numpy as np
import pandas as pd

from apertura.features.dataset import (
    DatosHistoricos,
    construir_dataset,
    normalizar_plazo_anios,
    verificar_sin_futuro,
)
from apertura.modelo.backtest import (
    Pliegue,
    calcular_metricas,
    ejecutar_backtest,
    generar_pliegues,
    intervalo_wilson,
    ordenar_cuantiles,
)


def _precios(fechas: pd.DatetimeIndex, inicio: float) -> pd.DataFrame:
    indice = np.arange(len(fechas))
    cierre = inicio + indice * 0.04 + np.sin(indice / 7)
    return pd.DataFrame(
        {
            "fecha": fechas,
            "apertura": cierre * (1 + np.where(indice % 2, 0.002, -0.001)),
            "maximo": cierre * 1.01,
            "minimo": cierre * 0.99,
            "cierre": cierre,
            "volumen": 1_000_000,
        }
    )


def datos_sinteticos(periodos: int = 1_100, inicio: str = "2010-01-04") -> DatosHistoricos:
    """Fuentes sintéticas, con festivo y horarios suficientes para el contrato."""
    fechas = pd.bdate_range(inicio, periods=periodos).delete(100)
    precios = {
        codigo: _precios(fechas, 100 + posicion * 10)
        for posicion, codigo in enumerate(
            (
                "VOO",
                "SPY",
                "^VIX",
                "ES=F",
                "NQ=F",
                "CL=F",
                "GC=F",
                "DX-Y.NYB",
                "^N225",
                "^HSI",
                "^STOXX50E",
                "^GDAXI",
            )
        )
    }
    observaciones = {
        codigo: pd.DataFrame({"fecha": fechas, "valor": 2 + np.arange(len(fechas)) / 1000})
        for codigo in ("DGS2", "DGS10", "T10Y2Y", "BAA10Y", "WALCL")
    }
    subastas = pd.DataFrame(
        {
            "fecha": pd.date_range(fechas[20], periods=30, freq="45D"),
            "tipo": ["note"] * 30,
            "plazo": ["9-Year 11-Month"] * 30,
            "bid_to_cover": np.linspace(2, 3, 30),
            "pct_indirectos": np.linspace(50, 60, 30),
        }
    )
    horario = pd.DataFrame(
        {
            "capturado_en": pd.to_datetime(
                [f"{fecha.date()} 08:00:00+00:00" for fecha in fechas]
                + [f"{fecha.date()} 16:00:00+00:00" for fecha in fechas]
            ),
            "precio": np.arange(len(fechas) * 2) + 4_000,
        }
    )
    return DatosHistoricos(precios, observaciones, subastas, horario, {"VOO": pd.DataFrame()})


def test_dividendo_evitar_falsa_baja() -> None:
    fechas = pd.to_datetime(["2024-01-02", "2024-01-03"])
    voo = pd.DataFrame({"fecha": fechas, "apertura": [100, 99], "cierre": [100, 100]})
    datos = DatosHistoricos(
        {"VOO": voo, "SPY": voo}, dividendos={"VOO": pd.DataFrame({"fecha": [fechas[1]], "monto": [1]})}
    )
    fila = construir_dataset(datos, "premarket").iloc[-1]
    assert fila.gap_pct_voo == 0
    assert fila.y_voo == 0


def test_anti_futuro_y_sabotaje() -> None:
    datos = datos_sinteticos(180)
    candidatas = construir_dataset(datos, "nocturna").fecha.iloc[40:].to_numpy()
    fechas = np.random.default_rng(42).choice(candidatas, size=30, replace=False).tolist()
    assert verificar_sin_futuro(datos, "nocturna", fechas)
    assert verificar_sin_futuro(datos, "premarket", fechas)

    def sabotaje(origen: DatosHistoricos, momento: str) -> pd.DataFrame:
        resultado = construir_dataset(origen, momento)
        cierre = origen.precios["VOO"][["fecha", "cierre"]]
        return resultado.merge(cierre.rename(columns={"cierre": "cierre_del_dia_sabotaje"}), on="fecha")

    assert not verificar_sin_futuro(datos, "nocturna", fechas, constructor=sabotaje)


def test_feriado_y_plazo_subasta() -> None:
    datos = datos_sinteticos(150)
    completo = construir_dataset(datos, "nocturna")
    # Tras el hueco artificial de fechas, merge_asof conserva el último retorno disponible.
    despues = completo.loc[completo.dias_desde_ultimo_mercado > 1].iloc[0]
    assert pd.notna(despues.retorno_1d_voo)
    assert normalizar_plazo_anios("9-Year 11-Month") == 10
    assert normalizar_plazo_anios("29-Year 11-Month") == 30


def test_metricas_neutral_baselines_cuantiles_y_pliegues() -> None:
    predicciones = pd.DataFrame(
        {
            "modelo": ["m"] * 4,
            "y": [1, 0, 1, 0],
            "gap_pct": [0.01, -0.01, 0.02, -0.02],
            "prob_alza": [0.8, 0.2, 0.5, 0.51],
            "p10": [-0.02] * 4,
            "p50": [0.0] * 4,
            "p90": [0.02] * 4,
            "baseline_siempre_alza": [1] * 4,
            "baseline_ayer": [1, 0, 1, 0],
            "baseline_futuros": [1, 0, 1, 0],
        }
    )
    metricas = calcular_metricas(predicciones).iloc[0]
    assert metricas.pct_senal == 0.5
    assert metricas.acierto == 1
    assert metricas.acierto_ayer == 1
    assert ordenar_cuantiles(np.array([3]), np.array([1]), np.array([2])) == (
        np.array([1]),
        np.array([2]),
        np.array([3]),
    )
    assert all(np.isnan(intervalo_wilson(0, 0)))
    dataset = pd.DataFrame({"fecha": pd.bdate_range("2011-01-03", "2018-12-31")})
    for pliegue in generar_pliegues(dataset, "nocturna"):
        assert isinstance(pliegue, Pliegue)
        assert not set(pliegue.entrenamiento) & set(pliegue.prueba)
        assert pliegue.entrenamiento.max() < pliegue.prueba.min()


def test_backtest_sintetico_ejecutable() -> None:
    datos = datos_sinteticos(1_500, inicio="2012-01-03")
    dataset = construir_dataset(datos, "nocturna")
    resultado = ejecutar_backtest(dataset, "nocturna", "voo", desde="2012-01-01")
    assert not resultado.empty
    assert (resultado.p10 <= resultado.p50).all()
    assert (resultado.p50 <= resultado.p90).all()
