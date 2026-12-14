"""Backtest walk-forward reproducible para las predicciones de Apertura."""

from __future__ import annotations

import argparse
import logging
import os
import time as reloj
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
import psycopg
from lightgbm import LGBMClassifier, LGBMRegressor
from sklearn.calibration import CalibratedClassifierCV
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from apertura.features.dataset import DatosHistoricos, construir_dataset
from apertura.modelo.reporte import escribir_informe

REGISTRO = logging.getLogger(__name__)
SEMILLA = 42
Momento = Literal["nocturna", "premarket"]


@dataclass(frozen=True)
class Pliegue:
    """Partición temporal expansiva sin solapamiento entre entrenamiento y prueba."""

    etiqueta: str
    entrenamiento: np.ndarray
    prueba: np.ndarray


def columnas_features(dataset: pd.DataFrame) -> list[str]:
    """Selecciona solo variables numéricas y excluye objetivo, corte y líneas base."""
    excluidas = {
        "fecha",
        "corte",
        "gap_pct_voo",
        "y_voo",
        "gap_pct_es_proxy",
        "y_es_proxy",
        "baseline_siempre_alza",
        "baseline_ayer",
        "baseline_futuros",
    }
    return [c for c in dataset.columns if c not in excluidas and pd.api.types.is_numeric_dtype(dataset[c])]


def generar_pliegues(dataset: pd.DataFrame, momento: Momento, desde: str = "2011-01-01") -> Iterator[Pliegue]:
    """Genera años expansivos nocturnos o trimestres expansivos premarket."""
    fechas = pd.to_datetime(dataset["fecha"])
    valido = fechas >= pd.Timestamp(desde)
    if momento == "nocturna":
        for ano in range(2016, int(fechas.max().year) + 1):
            prueba = np.flatnonzero(valido & (fechas.dt.year == ano))
            entrenamiento = np.flatnonzero(valido & (fechas < pd.Timestamp(ano, 1, 1)))
            if len(prueba) and len(entrenamiento):
                yield Pliegue(str(ano), entrenamiento, prueba)
        return
    inicio = pd.Timestamp("2025-01-01")
    trimestres = pd.period_range(inicio.to_period("Q"), fechas.max().to_period("Q"), freq="Q")
    for trimestre in trimestres:
        inicio_prueba = trimestre.start_time
        fin_prueba = trimestre.end_time.normalize()
        prueba = np.flatnonzero(valido & (fechas >= inicio_prueba) & (fechas <= fin_prueba))
        entrenamiento = np.flatnonzero(valido & (fechas < inicio_prueba))
        if len(prueba) and len(entrenamiento):
            yield Pliegue(str(trimestre), entrenamiento, prueba)


def intervalo_wilson(aciertos: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Intervalo de confianza Wilson bilateral al 95 %, sin aproximación normal pobre."""
    if total == 0:
        return (float("nan"), float("nan"))
    proporcion = aciertos / total
    denominador = 1 + z**2 / total
    centro = (proporcion + z**2 / (2 * total)) / denominador
    margen = z * np.sqrt(proporcion * (1 - proporcion) / total + z**2 / (4 * total**2)) / denominador
    return float(centro - margen), float(centro + margen)


def _preprocesador_logistico() -> Pipeline:
    return Pipeline(
        [
            ("imputar", SimpleImputer(strategy="median", add_indicator=True)),
            ("escalar", StandardScaler()),
            ("modelo", LogisticRegression(max_iter=2_000, random_state=SEMILLA)),
        ]
    )


def _preprocesador_arbol() -> SimpleImputer:
    return SimpleImputer(strategy="median", add_indicator=True)


def _calibrador_temporal(modelo: LGBMClassifier, y: pd.Series) -> CalibratedClassifierCV | LGBMClassifier:
    """Construye calibración sigmoid con pliegues temporales si hay clases suficientes."""
    if len(y) < 90 or y.nunique() < 2:
        return modelo
    cv = TimeSeriesSplit(n_splits=3)
    # Cada entrenamiento interno debe contener ambas clases; si no, el modelo base es más honesto.
    for entrenamiento, _ in cv.split(y):
        if y.iloc[entrenamiento].nunique() < 2:
            return modelo
    return CalibratedClassifierCV(modelo, method="sigmoid", cv=cv, ensemble=True)


def _modelo_lgbm() -> LGBMClassifier:
    return LGBMClassifier(
        n_estimators=300,
        learning_rate=0.03,
        num_leaves=15,
        min_child_samples=50,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=SEMILLA,
        n_jobs=1,
        verbosity=-1,
    )


def _modelos_rango() -> dict[float, LGBMRegressor]:
    return {
        alpha: LGBMRegressor(
            objective="quantile",
            alpha=alpha,
            n_estimators=300,
            learning_rate=0.03,
            num_leaves=15,
            min_child_samples=50,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=SEMILLA,
            n_jobs=1,
            verbosity=-1,
        )
        for alpha in (0.1, 0.5, 0.9)
    }


def ordenar_cuantiles(
    p10: np.ndarray, p50: np.ndarray, p90: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Evita cruces cuantílicos ordenando las tres estimaciones por fila."""
    ordenados = np.sort(np.column_stack([p10, p50, p90]), axis=1)
    return ordenados[:, 0], ordenados[:, 1], ordenados[:, 2]


def _predecir_pliegue(
    entrenamiento: pd.DataFrame, prueba: pd.DataFrame, objetivo: str, columnas: list[str]
) -> pd.DataFrame:
    y_entrenamiento = entrenamiento[f"y_{objetivo}"].astype(int)
    x_entrenamiento, x_prueba = entrenamiento[columnas], prueba[columnas]
    logistica = _preprocesador_logistico().fit(x_entrenamiento, y_entrenamiento)
    imputador = _preprocesador_arbol().fit(x_entrenamiento)
    x_entrenamiento_arbol = imputador.transform(x_entrenamiento)
    x_prueba_arbol = imputador.transform(x_prueba)
    lgbm = _calibrador_temporal(_modelo_lgbm(), y_entrenamiento).fit(x_entrenamiento_arbol, y_entrenamiento)
    rangos = _modelos_rango()
    y_rango = entrenamiento[f"gap_pct_{objetivo}"].astype(float)
    predicciones_rango = []
    for modelo in rangos.values():
        modelo.fit(x_entrenamiento_arbol, y_rango)
        predicciones_rango.append(modelo.predict(x_prueba_arbol))
    p10, p50, p90 = ordenar_cuantiles(*predicciones_rango)
    comun = prueba[
        [
            "fecha",
            f"y_{objetivo}",
            f"gap_pct_{objetivo}",
            "baseline_siempre_alza",
            "baseline_ayer",
            "baseline_futuros",
        ]
    ].copy()
    comun.columns = ["fecha", "y", "gap_pct", "baseline_siempre_alza", "baseline_ayer", "baseline_futuros"]
    comun["p10"], comun["p50"], comun["p90"] = p10, p50, p90
    salida = []
    for nombre, probabilidades in (
        ("logistica", logistica.predict_proba(x_prueba)[:, 1]),
        ("lightgbm_calibrado", lgbm.predict_proba(x_prueba_arbol)[:, 1]),
    ):
        parte = comun.copy()
        parte["modelo"] = nombre
        parte["prob_alza"] = probabilidades
        salida.append(parte)
    return pd.concat(salida, ignore_index=True)


def ejecutar_backtest(
    dataset: pd.DataFrame, momento: Momento, objetivo: str, desde: str = "2011-01-01"
) -> pd.DataFrame:
    """Evalúa un objetivo mediante pliegues estrictamente posteriores al entrenamiento."""
    requeridas = [f"y_{objetivo}", f"gap_pct_{objetivo}"]
    if any(c not in dataset for c in requeridas):
        raise ValueError(f"No existe el objetivo {objetivo!r} en el dataset")
    datos = dataset.dropna(subset=requeridas).reset_index(drop=True)
    if momento == "premarket":
        if "es_overnight" not in datos:
            return pd.DataFrame(
                columns=["fecha", "y", "gap_pct", "modelo", "prob_alza", "p10", "p50", "p90", "pliegue"]
            )
        datos = datos.dropna(subset=["es_overnight"]).reset_index(drop=True)
    if datos.empty:
        return pd.DataFrame(
            columns=["fecha", "y", "gap_pct", "modelo", "prob_alza", "p10", "p50", "p90", "pliegue"]
        )
    columnas = columnas_features(datos)
    resultados: list[pd.DataFrame] = []
    for pliegue in generar_pliegues(datos, momento, desde):
        entrenamiento, prueba = datos.iloc[pliegue.entrenamiento], datos.iloc[pliegue.prueba]
        if entrenamiento[f"y_{objetivo}"].nunique() < 2 or len(entrenamiento) < 30:
            continue
        prediccion = _predecir_pliegue(entrenamiento, prueba, objetivo, columnas)
        prediccion["pliegue"] = pliegue.etiqueta
        resultados.append(prediccion)
    if not resultados:
        return pd.DataFrame(
            columns=["fecha", "y", "gap_pct", "modelo", "prob_alza", "p10", "p50", "p90", "pliegue"]
        )
    return pd.concat(resultados, ignore_index=True)


def calcular_metricas(predicciones: pd.DataFrame, agrupador: str | None = None) -> pd.DataFrame:
    """Métricas únicamente en días con señal, incluidas líneas base en esos mismos días."""
    if predicciones.empty:
        return pd.DataFrame()
    trabajo = predicciones.copy()
    trabajo["senal"] = (trabajo["prob_alza"] < 0.45) | (trabajo["prob_alza"] > 0.55)
    trabajo["prediccion"] = (trabajo["prob_alza"] > 0.55).astype(int)
    trabajo["periodo"] = trabajo[agrupador] if agrupador else "Total"
    filas: list[dict[str, object]] = []
    for (periodo, modelo), grupo in trabajo.groupby(["periodo", "modelo"], dropna=False):
        con_senal = grupo.loc[grupo["senal"]].copy()
        n = len(con_senal)
        aciertos = int((con_senal["prediccion"] == con_senal["y"]).sum())
        inferior, superior = intervalo_wilson(aciertos, n)
        fila: dict[str, object] = {
            "periodo": periodo,
            "modelo": modelo,
            "dias": len(grupo),
            "pct_senal": n / len(grupo) if len(grupo) else np.nan,
            "acierto": aciertos / n if n else np.nan,
            "ic95_inferior": inferior,
            "ic95_superior": superior,
            "auc": _auc_seguro(con_senal),
            "brier": _brier_seguro(con_senal),
            "cobertura_80": (
                (con_senal["gap_pct"] >= con_senal["p10"]) & (con_senal["gap_pct"] <= con_senal["p90"])
            ).mean()
            if n
            else np.nan,
            "ancho_medio": (con_senal["p90"] - con_senal["p10"]).mean() if n else np.nan,
        }
        for base in ("siempre_alza", "ayer", "futuros"):
            valores = con_senal[f"baseline_{base}"].dropna()
            fila[f"acierto_{base}"] = (
                (valores.astype(int) == con_senal.loc[valores.index, "y"]).mean() if len(valores) else np.nan
            )
        filas.append(fila)
    return pd.DataFrame(filas)


def _auc_seguro(datos: pd.DataFrame) -> float:
    return (
        float(roc_auc_score(datos["y"], datos["prob_alza"]))
        if len(datos) and datos["y"].nunique() == 2
        else np.nan
    )


def _brier_seguro(datos: pd.DataFrame) -> float:
    return float(brier_score_loss(datos["y"], datos["prob_alza"])) if len(datos) else np.nan


def cargar_datos_postgres(url: str) -> DatosHistoricos:
    """Lee exclusivamente las tablas históricas que necesita el backtest."""
    codigos_precios = [
        "VOO",
        "SPY",
        "ES=F",
        "NQ=F",
        "^N225",
        "^HSI",
        "^STOXX50E",
        "^GDAXI",
        "^VIX",
        "DX-Y.NYB",
        "CL=F",
        "GC=F",
    ]
    codigos_fred = ["DGS2", "DGS10", "T10Y2Y", "BAA10Y", "WALCL"]
    with psycopg.connect(url) as conexion:
        precios_largos = _consulta(
            conexion,
            """select s.codigo, p.fecha, p.apertura, p.maximo, p.minimo, p.cierre, p.volumen
               from precio_diario p join serie s on s.id = p.serie_id
               where s.codigo = any(%s) order by p.fecha""",
            (codigos_precios,),
        )
        observaciones_largas = _consulta(
            conexion,
            """select s.codigo, o.fecha, o.valor from observacion o join serie s on s.id = o.serie_id
               where s.codigo = any(%s) order by o.fecha""",
            (codigos_fred,),
        )
        subastas = _consulta(
            conexion,
            "select fecha, tipo, plazo, tasa_alta, bid_to_cover, pct_indirectos, cusip "
            "from subasta_tesoro order by fecha",
        )
        es = _consulta(
            conexion,
            """select p.capturado_en, p.precio from precio_puntual p join serie s on s.id = p.serie_id
               where s.codigo = 'ES=F' order by p.capturado_en""",
        )
        try:
            dividendos_largos = _consulta(
                conexion,
                """select s.codigo, d.fecha, d.monto from dividendo d join serie s on s.id = d.serie_id
                   where s.codigo in ('VOO', 'SPY') order by d.fecha""",
            )
        except psycopg.errors.UndefinedTable:
            REGISTRO.warning("La tabla dividendo aún no existe; se usarán dividendos cero.")
            dividendos_largos = pd.DataFrame(columns=["codigo", "fecha", "monto"])
    return DatosHistoricos(
        precios={
            c: g.drop(columns="codigo").reset_index(drop=True) for c, g in precios_largos.groupby("codigo")
        },
        observaciones={
            c: g.drop(columns="codigo").reset_index(drop=True)
            for c, g in observaciones_largas.groupby("codigo")
        },
        subastas=subastas,
        es_horario=es,
        dividendos={
            c: g.drop(columns="codigo").reset_index(drop=True) for c, g in dividendos_largos.groupby("codigo")
        },
    )


def _consulta(conexion: psycopg.Connection, sql: str, parametros: tuple[object, ...] = ()) -> pd.DataFrame:
    with conexion.cursor() as cursor:
        cursor.execute(sql, parametros)
        columnas = [c.name for c in cursor.description]
        return pd.DataFrame(cursor.fetchall(), columns=columnas)


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada: carga DATABASE_URL, ejecuta y escribe el informe Markdown."""
    parser = argparse.ArgumentParser(description="Backtest walk-forward de Apertura")
    parser.add_argument("--desde", default="2011-01-01")
    parser.add_argument("--salida", default="../docs/backtest.md")
    argumentos = parser.parse_args(argv)
    url = os.environ.get("DATABASE_URL")
    if not url:
        parser.error("DATABASE_URL es obligatorio")
    inicio = reloj.perf_counter()
    datos = cargar_datos_postgres(url)
    resumenes: dict[tuple[str, str], pd.DataFrame] = {}
    for momento in ("nocturna", "premarket"):
        dataset = construir_dataset(datos, momento)
        for objetivo in ("voo", "es_proxy"):
            predicciones = ejecutar_backtest(dataset, momento, objetivo, argumentos.desde)
            por_periodo = calcular_metricas(predicciones, "pliegue")
            total = calcular_metricas(predicciones)
            resumenes[(momento, objetivo)] = pd.concat([por_periodo, total], ignore_index=True)
    duracion = reloj.perf_counter() - inicio
    escribir_informe(Path(argumentos.salida), resumenes, duracion)
    REGISTRO.info("Backtest terminado en %.2f s", duracion)
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    raise SystemExit(main())
