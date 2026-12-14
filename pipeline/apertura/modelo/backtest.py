"""Backtest walk-forward reproducible para las predicciones de Apertura."""

from __future__ import annotations

import argparse
import json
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


@dataclass(frozen=True)
class ParametrosModelo:
    """Hiperparametros reproducibles; las pruebas pueden usar pocos arboles."""

    n_estimators: int = 300
    learning_rate: float = 0.03
    num_leaves: int = 15
    min_child_samples: int = 50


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


def _modelo_lgbm(parametros: ParametrosModelo) -> LGBMClassifier:
    return LGBMClassifier(
        n_estimators=parametros.n_estimators,
        learning_rate=parametros.learning_rate,
        num_leaves=parametros.num_leaves,
        min_child_samples=parametros.min_child_samples,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=SEMILLA,
        n_jobs=1,
        verbosity=-1,
    )


def _modelos_rango(parametros: ParametrosModelo) -> dict[float, LGBMRegressor]:
    return {
        alpha: LGBMRegressor(
            objective="quantile",
            alpha=alpha,
            n_estimators=parametros.n_estimators,
            learning_rate=parametros.learning_rate,
            num_leaves=parametros.num_leaves,
            min_child_samples=parametros.min_child_samples,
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


def cuantil_cqr(errores: np.ndarray, cobertura: float = 0.8) -> float:
    """Cuantil conformal finito: rango ceil((n + 1) * cobertura) / n."""
    limpios = np.sort(np.asarray(errores, dtype=float)[np.isfinite(errores)])
    if not len(limpios):
        return 0.0
    indice = min(int(np.ceil((len(limpios) + 1) * cobertura)), len(limpios)) - 1
    return float(limpios[indice])


def aplicar_cqr(
    p10: np.ndarray,
    p90: np.ndarray,
    y_calibracion: np.ndarray,
    p10_calibracion: np.ndarray,
    p90_calibracion: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, float]:
    """Ensancha un intervalo cuantílico con residuos de la calibración temporal."""
    errores = np.maximum(p10_calibracion - y_calibracion, y_calibracion - p90_calibracion)
    q = cuantil_cqr(errores)
    return p10 - q, p90 + q, q


def _particion_cqr(entrenamiento: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Deja el último 20 % temporal solo para calibrar el intervalo."""
    corte = max(1, int(np.floor(len(entrenamiento) * 0.8)))
    return entrenamiento.iloc[:corte], entrenamiento.iloc[corte:]


def ajustar_rango_cqr(
    entrenamiento: pd.DataFrame,
    prueba: pd.DataFrame,
    objetivo: str,
    columnas: list[str],
    parametros: ParametrosModelo,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Ajusta cuantiles LightGBM y calibra el intervalo al 80 % con CQR temporal."""
    p10, p50, p90, _, _ = _ajustar_rango_cqr_detallado(entrenamiento, prueba, objetivo, columnas, parametros)
    return p10, p50, p90


def _ajustar_rango_cqr_detallado(
    entrenamiento: pd.DataFrame,
    prueba: pd.DataFrame,
    objetivo: str,
    columnas: list[str],
    parametros: ParametrosModelo,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Calcula el CQR y conserva los cuantiles sin conformal para el informe histórico."""
    ajuste_rango, calibracion_rango = _particion_cqr(entrenamiento)
    imputador_rango = _preprocesador_arbol().fit(ajuste_rango[columnas])
    x_ajuste_rango = imputador_rango.transform(ajuste_rango[columnas])
    x_calibracion_rango = imputador_rango.transform(calibracion_rango[columnas])
    x_prueba_rango = imputador_rango.transform(prueba[columnas])
    modelos_rango = _modelos_rango(parametros)
    predicciones_prueba: list[np.ndarray] = []
    predicciones_calibracion: list[np.ndarray] = []
    y_rango = ajuste_rango[f"gap_pct_{objetivo}"].astype(float)
    for modelo in modelos_rango.values():
        modelo.fit(x_ajuste_rango, y_rango)
        predicciones_prueba.append(modelo.predict(x_prueba_rango))
        predicciones_calibracion.append(modelo.predict(x_calibracion_rango))
    p10_sin_conformal, p50, p90_sin_conformal = ordenar_cuantiles(*predicciones_prueba)
    p10_calibracion, _, p90_calibracion = ordenar_cuantiles(*predicciones_calibracion)
    p10, p90, _ = aplicar_cqr(
        p10_sin_conformal,
        p90_sin_conformal,
        calibracion_rango[f"gap_pct_{objetivo}"].to_numpy(dtype=float),
        p10_calibracion,
        p90_calibracion,
    )
    return p10, p50, p90, p10_sin_conformal, p90_sin_conformal


def _features_sigue_futuros(datos: pd.DataFrame, columnas: list[str]) -> pd.DataFrame:
    """Añade las dos transformaciones de futuros sin alterar las features generales."""
    salida = datos.loc[:, columnas].copy()
    overnight = pd.to_numeric(datos["es_overnight"], errors="coerce")
    volatilidad = pd.to_numeric(
        datos.get("volatilidad_20d_voo", pd.Series(np.nan, index=datos.index)), errors="coerce"
    )
    salida["abs_es_overnight"] = overnight.abs()
    salida["es_overnight_sobre_volatilidad_20d"] = overnight / volatilidad.replace(0, np.nan)
    return salida


def objetivo_sigue_futuros(gap_pct: pd.Series, es_overnight: pd.Series) -> pd.Series:
    """Uno cuando la apertura observada conserva el signo de los futuros."""
    return (np.sign(gap_pct.astype(float)) == np.sign(es_overnight.astype(float))).astype(int)


def probabilidad_alza_sigue_futuros(p_sigue: np.ndarray, es_overnight: pd.Series) -> np.ndarray:
    """Convierte P(seguir futuros) a P(apertura al alza)."""
    return np.where(es_overnight.to_numpy(dtype=float) > 0, p_sigue, 1 - p_sigue)


def _predecir_pliegue(
    entrenamiento: pd.DataFrame,
    prueba: pd.DataFrame,
    objetivo: str,
    columnas: list[str],
    parametros: ParametrosModelo,
    incluir_sigue_futuros: bool,
) -> pd.DataFrame:
    y_entrenamiento = entrenamiento[f"y_{objetivo}"].astype(int)
    x_entrenamiento, x_prueba = entrenamiento[columnas], prueba[columnas]
    logistica = _preprocesador_logistico().fit(x_entrenamiento, y_entrenamiento)
    imputador = _preprocesador_arbol().fit(x_entrenamiento)
    x_entrenamiento_arbol = imputador.transform(x_entrenamiento)
    x_prueba_arbol = imputador.transform(x_prueba)
    lgbm = _calibrador_temporal(_modelo_lgbm(parametros), y_entrenamiento).fit(
        x_entrenamiento_arbol, y_entrenamiento
    )

    p10, p50, p90, p10_sin_conformal, p90_sin_conformal = _ajustar_rango_cqr_detallado(
        entrenamiento, prueba, objetivo, columnas, parametros
    )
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
    comun["p10_sin_conformal"], comun["p90_sin_conformal"] = p10_sin_conformal, p90_sin_conformal
    salida = []
    for nombre, probabilidades in (
        ("logistica", logistica.predict_proba(x_prueba)[:, 1]),
        ("lightgbm_calibrado", lgbm.predict_proba(x_prueba_arbol)[:, 1]),
    ):
        parte = comun.copy()
        parte["modelo"] = nombre
        parte["prob_alza"] = probabilidades
        salida.append(parte)
    if incluir_sigue_futuros:
        x_sigue_entrenamiento = _features_sigue_futuros(entrenamiento, columnas)
        x_sigue_prueba = _features_sigue_futuros(prueba, columnas)
        y_sigue = objetivo_sigue_futuros(entrenamiento[f"gap_pct_{objetivo}"], entrenamiento["es_overnight"])
        for nombre, modelo in (
            ("sigue_futuros_logistica", _preprocesador_logistico()),
            ("sigue_futuros_lightgbm_calibrado", _calibrador_temporal(_modelo_lgbm(parametros), y_sigue)),
        ):
            if y_sigue.nunique() < 2:
                p_sigue = np.full(len(prueba), float(y_sigue.iloc[0]))
            elif nombre.endswith("logistica"):
                p_sigue = modelo.fit(x_sigue_entrenamiento, y_sigue).predict_proba(x_sigue_prueba)[:, 1]
            else:
                imputador_sigue = _preprocesador_arbol().fit(x_sigue_entrenamiento)
                p_sigue = modelo.fit(imputador_sigue.transform(x_sigue_entrenamiento), y_sigue).predict_proba(
                    imputador_sigue.transform(x_sigue_prueba)
                )[:, 1]
            parte = comun.copy()
            parte["modelo"] = nombre
            # Si los futuros caen, seguirlos implica una menor probabilidad de alza.
            parte["prob_alza"] = probabilidad_alza_sigue_futuros(p_sigue, prueba["es_overnight"])
            salida.append(parte)
    return pd.concat(salida, ignore_index=True)


def filas_entrenables(dataset: pd.DataFrame, momento: Momento, objetivo: str) -> pd.DataFrame:
    """Filas con objetivo conocido; en premarket, solo las que tienen dato de futuros ES.

    El backtest y la producción usan esta misma función para entrenar con las mismas filas.
    """
    datos = dataset.dropna(subset=[f"y_{objetivo}", f"gap_pct_{objetivo}"])
    if momento == "premarket" and "es_overnight" in datos:
        datos = datos.dropna(subset=["es_overnight"])
    return datos.reset_index(drop=True)


def ejecutar_backtest(
    dataset: pd.DataFrame,
    momento: Momento,
    objetivo: str,
    desde: str = "2011-01-01",
    parametros: ParametrosModelo | None = None,
) -> pd.DataFrame:
    """Evalúa un objetivo mediante pliegues estrictamente posteriores al entrenamiento."""
    requeridas = [f"y_{objetivo}", f"gap_pct_{objetivo}"]
    if any(c not in dataset for c in requeridas):
        raise ValueError(f"No existe el objetivo {objetivo!r} en el dataset")
    datos = filas_entrenables(dataset, momento, objetivo)
    if momento == "premarket":
        if "es_overnight" not in datos:
            return pd.DataFrame(
                columns=[
                    "fecha",
                    "y",
                    "gap_pct",
                    "modelo",
                    "prob_alza",
                    "p10",
                    "p50",
                    "p90",
                    "p10_sin_conformal",
                    "p90_sin_conformal",
                    "pliegue",
                ]
            )
    if datos.empty:
        return pd.DataFrame(
            columns=[
                "fecha",
                "y",
                "gap_pct",
                "modelo",
                "prob_alza",
                "p10",
                "p50",
                "p90",
                "p10_sin_conformal",
                "p90_sin_conformal",
                "pliegue",
            ]
        )
    columnas = columnas_features(datos)
    parametros = parametros or ParametrosModelo()
    resultados: list[pd.DataFrame] = []
    for pliegue in generar_pliegues(datos, momento, desde):
        entrenamiento, prueba = datos.iloc[pliegue.entrenamiento], datos.iloc[pliegue.prueba]
        if entrenamiento[f"y_{objetivo}"].nunique() < 2 or len(entrenamiento) < 30:
            continue
        prediccion = _predecir_pliegue(
            entrenamiento,
            prueba,
            objetivo,
            columnas,
            parametros,
            incluir_sigue_futuros=momento == "premarket",
        )
        prediccion["pliegue"] = pliegue.etiqueta
        resultados.append(prediccion)
    if not resultados:
        return pd.DataFrame(
            columns=[
                "fecha",
                "y",
                "gap_pct",
                "modelo",
                "prob_alza",
                "p10",
                "p50",
                "p90",
                "p10_sin_conformal",
                "p90_sin_conformal",
                "pliegue",
            ]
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
            "cobertura_80_sin_conformal": (
                (con_senal["gap_pct"] >= con_senal["p10_sin_conformal"])
                & (con_senal["gap_pct"] <= con_senal["p90_sin_conformal"])
            ).mean()
            if n and {"p10_sin_conformal", "p90_sin_conformal"}.issubset(con_senal)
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


def ejecutar_seleccion(
    datos: DatosHistoricos, desde: str
) -> tuple[dict[tuple[str, str], pd.DataFrame], dict[str, dict[str, object]]]:
    """Ejecuta el backtest y aplica la regla de selección para cada objetivo y momento."""
    from apertura.modelo.seleccion import seleccionar_produccion

    resumenes: dict[tuple[str, str], pd.DataFrame] = {}
    selecciones: dict[str, dict[str, object]] = {}
    for momento in ("nocturna", "premarket"):
        dataset = construir_dataset(datos, momento)
        for objetivo in ("voo", "es_proxy"):
            predicciones = ejecutar_backtest(dataset, momento, objetivo, desde)
            por_periodo = calcular_metricas(predicciones, "pliegue")
            total = calcular_metricas(predicciones)
            resumenes[(momento, objetivo)] = pd.concat([por_periodo, total], ignore_index=True)
            selecciones[f"{objetivo}:{momento}"] = seleccionar_produccion(predicciones)
    return resumenes, selecciones


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada: carga DATABASE_URL, ejecuta y escribe el informe Markdown."""
    parser = argparse.ArgumentParser(description="Backtest walk-forward de Apertura")
    parser.add_argument("--desde", default="2011-01-01")
    parser.add_argument("--salida", default="../docs/backtest.md")
    parser.add_argument("--seleccion", default="apertura/modelo/seleccion.json")
    argumentos = parser.parse_args(argv)
    url = os.environ.get("DATABASE_URL")
    if not url:
        parser.error("DATABASE_URL es obligatorio")
    inicio = reloj.perf_counter()
    datos = cargar_datos_postgres(url)
    resumenes, selecciones = ejecutar_seleccion(datos, argumentos.desde)
    duracion = reloj.perf_counter() - inicio
    escribir_informe(Path(argumentos.salida), resumenes, duracion, selecciones=selecciones)
    Path(argumentos.seleccion).write_text(
        json.dumps(selecciones, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    REGISTRO.info("Backtest terminado en %.2f s", duracion)
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    raise SystemExit(main())
