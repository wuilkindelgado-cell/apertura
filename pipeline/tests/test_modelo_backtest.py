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
    ParametrosModelo,
    Pliegue,
    aplicar_cqr,
    calcular_metricas,
    ejecutar_backtest,
    filas_entrenables,
    generar_pliegues,
    intervalo_wilson,
    objetivo_sigue_futuros,
    ordenar_cuantiles,
    probabilidad_alza_sigue_futuros,
)
from apertura.modelo.seleccion import elegir_entre_modelo_y_lineas_base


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


def datos_sinteticos(periodos: int = 700, inicio: str = "2014-01-03") -> DatosHistoricos:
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
    instantes_8 = [
        pd.Timestamp(fecha.date()).tz_localize("America/New_York") + pd.Timedelta(hours=8) for fecha in fechas
    ]
    instantes_16 = [
        pd.Timestamp(fecha.date()).tz_localize("America/New_York") + pd.Timedelta(hours=16)
        for fecha in fechas
    ]
    horario = pd.DataFrame(
        {"capturado_en": instantes_8 + instantes_16, "precio": np.arange(len(fechas) * 2) + 4_000}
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


def test_fecha_objetivo_agrega_fila_sin_objetivo_y_no_altera_el_historico() -> None:
    datos = datos_sinteticos(120)
    historico = construir_dataset(datos, "premarket")
    fecha = (historico.fecha.max() + pd.offsets.BDay()).normalize()
    con_objetivo = construir_dataset(datos, "premarket", fecha_objetivo=fecha)

    pd.testing.assert_frame_equal(historico, con_objetivo.iloc[:-1].reset_index(drop=True))
    fila = con_objetivo.iloc[-1]
    assert fila.fecha == fecha
    assert pd.isna(fila.y_voo)
    assert pd.isna(fila.gap_pct_voo)
    assert fila.corte.hour == 9 and fila.corte.minute == 15


def test_anti_futuro_y_sabotaje() -> None:
    datos = datos_sinteticos(180)
    candidatas = construir_dataset(datos, "nocturna").fecha.iloc[40:].to_numpy()
    fechas = np.random.default_rng(42).choice(candidatas, size=10, replace=False).tolist()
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
    # Se busca el primer hueco con al menos 25 días previos de historia (antes no hay retorno calculable).
    con_historia = completo.iloc[25:]
    despues = con_historia.loc[con_historia.dias_desde_ultimo_mercado > 1].iloc[0]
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
    datos = datos_sinteticos(650, inicio="2014-01-03")
    dataset = construir_dataset(datos, "nocturna")
    resultado = ejecutar_backtest(
        dataset, "nocturna", "voo", desde="2014-01-01", parametros=ParametrosModelo(n_estimators=12)
    )
    assert not resultado.empty
    assert (resultado.p10 <= resultado.p50).all()
    assert (resultado.p50 <= resultado.p90).all()


def test_sigue_futuros_objetivo_y_conversion_a_probabilidad_alza() -> None:
    gap = pd.Series([0.01, -0.01, 0.01, -0.01])
    futuros = pd.Series([0.002, -0.002, -0.002, 0.002])
    assert objetivo_sigue_futuros(gap, futuros).tolist() == [1, 1, 0, 0]
    probabilidades = probabilidad_alza_sigue_futuros(np.array([0.8, 0.8, 0.3, 0.3]), futuros)
    assert np.allclose(probabilidades, [0.8, 0.2, 0.7, 0.3])


def test_cqr_alcanza_cobertura_esperada_con_ruido_heterocedastico() -> None:
    generador = np.random.default_rng(42)
    x_calibracion = generador.uniform(-1, 1, 1_500)
    sigma_calibracion = 0.01 + 0.04 * np.abs(x_calibracion)
    y_calibracion = generador.normal(0, sigma_calibracion)
    # El intervalo base es demasiado estrecho y el CQR debe corregirlo.
    p10_calibracion = np.full_like(y_calibracion, -0.012)
    p90_calibracion = np.full_like(y_calibracion, 0.012)
    x_prueba = generador.uniform(-1, 1, 4_000)
    y_prueba = generador.normal(0, 0.01 + 0.04 * np.abs(x_prueba))
    p10, p90, _ = aplicar_cqr(
        np.full_like(y_prueba, -0.012),
        np.full_like(y_prueba, 0.012),
        y_calibracion,
        p10_calibracion,
        p90_calibracion,
    )
    cobertura = ((y_prueba >= p10) & (y_prueba <= p90)).mean()
    assert 0.76 <= cobertura <= 0.84


def test_regla_de_seleccion_modelo_y_linea_base() -> None:
    gana = elegir_entre_modelo_y_lineas_base("modelo", 90, 100, {"baseline_futuros": 70})
    sin_ic = elegir_entre_modelo_y_lineas_base("modelo", 59, 100, {"baseline_futuros": 55})
    pierde = elegir_entre_modelo_y_lineas_base("modelo", 50, 100, {"baseline_futuros": 60})
    assert gana.elegido == "modelo"
    assert sin_ic.elegido == "baseline_futuros"
    assert pierde.elegido == "baseline_futuros"


def test_filas_entrenables_premarket_exige_futuros_y_nocturna_no() -> None:
    # Regresión #25: la producción entrenaba el rango premarket con días sin futuros (2010-2024)
    # y el rango ignoraba es_overnight. Backtest y producción deben usar las mismas filas.
    dataset = pd.DataFrame(
        {
            "fecha": pd.date_range("2024-07-24", periods=4),
            "y_voo": [1, 0, 1, pd.NA],
            "gap_pct_voo": [0.01, -0.01, 0.002, np.nan],
            "es_overnight": [np.nan, -0.004, 0.003, 0.01],
        }
    )
    premarket = filas_entrenables(dataset, "premarket", "voo")
    assert premarket["fecha"].dt.day.tolist() == [25, 26]
    nocturna = filas_entrenables(dataset, "nocturna", "voo")
    assert nocturna["fecha"].dt.day.tolist() == [24, 25, 26]
