"""Backtest honesto de la dirección de VOO entre cada corte intradía y el cierre.

Las barras horarias están fechadas por su inicio.  Por eso, una predicción al
corte 10:30 usa el ``Close`` de la barra que comenzó a las 09:30, pero nunca
la barra que comienza a las 10:30.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from apertura.modelo.backtest import intervalo_wilson

SEMILLA = 42
CORTES = ("10:30", "11:30", "12:30", "13:30", "14:30", "15:30")
NOMBRES_CSV = ("voo_1h", "es_1h", "vix_1h", "voo_1d")


@dataclass(frozen=True)
class PliegueMensual:
    """Índices de un pliegue y la fecha que separa entrenamiento de prueba."""

    etiqueta: str
    inicio_prueba: pd.Timestamp
    entrenamiento: np.ndarray
    prueba: np.ndarray


def cargar_csv(directorio: str | Path) -> dict[str, pd.DataFrame]:
    """Carga los cuatro CSV esperados y normaliza los índices horarios a Nueva York."""
    directorio = Path(directorio)
    datos: dict[str, pd.DataFrame] = {}
    for nombre in NOMBRES_CSV:
        ruta = directorio / f"{nombre}.csv"
        if not ruta.exists():
            raise FileNotFoundError(f"No existe el CSV requerido: {ruta}")
        tabla = pd.read_csv(ruta, index_col=0)
        if nombre.endswith("1h"):
            indice = pd.to_datetime(tabla.index, utc=True).tz_convert("America/New_York")
            indice.name = "hora_et"
        else:
            indice = pd.to_datetime(tabla.index)
            indice.name = "Date"
        tabla.index = indice
        datos[nombre] = tabla.sort_index()
    return datos


def _fecha_local(indice: pd.DatetimeIndex) -> pd.Series:
    """Devuelve la fecha local de un índice horario, conservando su alineación."""
    return pd.Series(indice.date, index=indice)


def _barra_de_corte(dia: pd.Timestamp, corte: str) -> pd.Timestamp:
    """Construye el instante de inicio del corte con la zona de ``dia``."""
    hora, minuto = map(int, corte.split(":"))
    return dia.replace(hour=hora, minute=minuto, second=0, microsecond=0)


def _ultimo_antes(datos: pd.DataFrame, limite: pd.Timestamp) -> pd.Series | None:
    """Última barra cuyo inicio cumple el límite de información disponible."""
    disponibles = datos.loc[datos.index <= limite]
    return disponibles.iloc[-1] if not disponibles.empty else None


def _ultimo_del_dia_anterior(datos: pd.DataFrame, fecha: object) -> pd.Series | None:
    """Última barra de calendario anterior a ``fecha`` sin usar la sesión actual."""
    fechas = _fecha_local(datos.index)
    anteriores = datos.loc[fechas < fecha]
    return anteriores.iloc[-1] if not anteriores.empty else None


def _retorno(numerador: float, denominador: float) -> float:
    """Calcula retorno simple y deja nulo un denominador ausente o inválido."""
    if not np.isfinite(denominador) or denominador == 0:
        return float("nan")
    return float(numerador / denominador - 1)


def _preparar_horario(datos: pd.DataFrame) -> pd.DataFrame:
    """Copia y exige el conjunto mínimo de columnas OHLCV para las barras."""
    requeridas = {"Open", "High", "Low", "Close", "Volume"}
    faltantes = requeridas.difference(datos.columns)
    if faltantes:
        raise ValueError(f"Faltan columnas OHLCV: {', '.join(sorted(faltantes))}")
    salida = datos.loc[:, ["Open", "High", "Low", "Close", "Volume"]].copy()
    salida.index = pd.DatetimeIndex(salida.index)
    if salida.index.tz is None:
        salida.index = salida.index.tz_localize("America/New_York")
    else:
        salida.index = salida.index.tz_convert("America/New_York")
    return salida.sort_index()


def construir_dataset(voo_1h: pd.DataFrame, es_1h: pd.DataFrame, vix_1h: pd.DataFrame) -> pd.DataFrame:
    """Construye una fila por día y corte sin consultar barras posteriores al corte.

    La barra de 15:30 aporta el objetivo (cierre de la sesión), nunca una
    característica de ningún corte.  Se eliminan de entrada sesiones VOO sin
    sus siete barras regulares o sin el cierre de 15:30.
    """
    voo, es, vix = map(_preparar_horario, (voo_1h, es_1h, vix_1h))
    fechas_voo = _fecha_local(voo.index)
    sesiones: list[tuple[object, pd.DataFrame]] = []
    for fecha, sesion in voo.groupby(fechas_voo, sort=True):
        sesion = sesion.sort_index()
        inicio_dia = sesion.index[0].normalize()
        cierre_inicio = _barra_de_corte(inicio_dia, "15:30")
        if len(sesion) >= 7 and cierre_inicio in sesion.index:
            sesiones.append((fecha, sesion))
    filas: list[dict[str, object]] = []

    for numero_sesion, (fecha, sesion) in enumerate(sesiones):
        inicio_dia = sesion.index[0].normalize()
        cierre_inicio = _barra_de_corte(inicio_dia, "15:30")
        cierre_dia = float(sesion.loc[cierre_inicio, "Close"])
        cierre_ayer = (
            float(
                sesiones[numero_sesion - 1][1].loc[
                    _barra_de_corte(sesiones[numero_sesion - 1][1].index[0].normalize(), "15:30"), "Close"
                ]
            )
            if numero_sesion >= 1
            else float("nan")
        )
        cierre_anteayer = (
            float(
                sesiones[numero_sesion - 2][1].loc[
                    _barra_de_corte(sesiones[numero_sesion - 2][1].index[0].normalize(), "15:30"), "Close"
                ]
            )
            if numero_sesion >= 2
            else float("nan")
        )

        for corte in CORTES:
            instante_corte = _barra_de_corte(inicio_dia, corte)
            observadas = sesion.loc[sesion.index < instante_corte]
            if observadas.empty:
                continue
            precio = float(observadas.iloc[-1]["Close"])
            maximo, minimo = float(observadas["High"].max()), float(observadas["Low"].min())
            rango = maximo - minimo
            limite_externo = instante_corte - pd.Timedelta(hours=1)
            es_previas = es.loc[es.index <= limite_externo]
            vix_ahora = _ultimo_antes(vix, limite_externo)
            vix_ayer = _ultimo_del_dia_anterior(vix, fecha)
            ultima = observadas.iloc[-1]
            hace_dos = observadas.iloc[-2] if len(observadas) >= 2 else None

            filas.append(
                {
                    "fecha": pd.Timestamp(fecha),
                    "corte": corte,
                    "ret_desde_apertura": _retorno(precio, float(observadas.iloc[0]["Open"])),
                    "ret_desde_cierre_ayer": _retorno(precio, cierre_ayer),
                    "gap_apertura": _retorno(float(observadas.iloc[0]["Open"]), cierre_ayer),
                    "ret_ultima_hora": _retorno(precio, float(ultima["Open"])),
                    "ret_2h": _retorno(precio, float(hace_dos["Open"])) if hace_dos is not None else np.nan,
                    "rango_pct": rango / precio if precio else np.nan,
                    "posicion_rango": (precio - minimo) / rango if rango else 0.5,
                    "volumen_acumulado": float(observadas["Volume"].sum()),
                    "vix_nivel": float(vix_ahora["Close"]) if vix_ahora is not None else np.nan,
                    "vix_cambio_dia": (
                        _retorno(float(vix_ahora["Close"]), float(vix_ayer["Close"]))
                        if vix_ahora is not None and vix_ayer is not None
                        else np.nan
                    ),
                    "es_ret_1h": (
                        _retorno(float(es_previas.iloc[-1]["Close"]), float(es_previas.iloc[-2]["Close"]))
                        if len(es_previas) >= 2
                        else np.nan
                    ),
                    "ret_ayer": _retorno(cierre_ayer, cierre_anteayer),
                    "minutos_hasta_cierre": int(
                        (cierre_inicio + pd.Timedelta(minutes=30) - instante_corte).total_seconds() / 60
                    ),
                    "dia_semana": inicio_dia.day_of_week,
                    "sube_al_cierre": int(cierre_dia > precio),
                    "ret_hasta_cierre": _retorno(cierre_dia, precio),
                }
            )

    columnas = [
        "fecha",
        "corte",
        "ret_desde_apertura",
        "ret_desde_cierre_ayer",
        "gap_apertura",
        "ret_ultima_hora",
        "ret_2h",
        "rango_pct",
        "posicion_rango",
        "volumen_relativo",
        "vix_nivel",
        "vix_cambio_dia",
        "es_ret_1h",
        "ret_ayer",
        "minutos_hasta_cierre",
        "dia_semana",
        "sube_al_cierre",
        "ret_hasta_cierre",
    ]
    if not filas:
        return pd.DataFrame(columns=columnas)
    salida = pd.DataFrame(filas).sort_values(["fecha", "corte"]).reset_index(drop=True)
    historico = salida.groupby("corte", sort=False)["volumen_acumulado"].transform(
        lambda valores: valores.shift().rolling(20, min_periods=1).mean()
    )
    salida["volumen_relativo"] = salida["volumen_acumulado"] / historico.replace(0, np.nan)
    return salida.drop(columns="volumen_acumulado").loc[:, columnas]


def generar_pliegues_mensuales(
    dataset: pd.DataFrame, inicio_prueba_dias: int = 250
) -> Iterator[PliegueMensual]:
    """Genera meses de prueba con al menos ``inicio_prueba_dias`` previos."""
    fechas = pd.to_datetime(dataset["fecha"])
    dias = pd.DatetimeIndex(sorted(fechas.dropna().unique()))
    for mes in pd.period_range(dias.min().to_period("M"), dias.max().to_period("M"), freq="M"):
        inicio = mes.start_time
        prueba = np.flatnonzero((fechas >= inicio) & (fechas <= mes.end_time))
        entrenamiento = np.flatnonzero(fechas < inicio)
        if len(prueba) and len(pd.unique(fechas.iloc[entrenamiento])) >= inicio_prueba_dias:
            yield PliegueMensual(str(mes), inicio, entrenamiento, prueba)


def _modelo_logistico() -> Pipeline:
    return Pipeline(
        [
            ("imputar", SimpleImputer(strategy="median", add_indicator=True)),
            ("escalar", StandardScaler()),
            ("modelo", LogisticRegression(max_iter=2_000, random_state=SEMILLA)),
        ]
    )


def _modelo_lgbm() -> LGBMClassifier:
    return LGBMClassifier(
        n_estimators=200,
        learning_rate=0.03,
        num_leaves=15,
        min_child_samples=40,
        random_state=SEMILLA,
        n_jobs=1,
        verbosity=-1,
    )


def _calibrador_temporal(modelo: LGBMClassifier, y: pd.Series) -> CalibratedClassifierCV | LGBMClassifier:
    """Calibra sigmoid solo si tres particiones temporales tienen ambas clases."""
    if len(y) < 90 or y.nunique() < 2:
        return modelo
    cv = TimeSeriesSplit(n_splits=3)
    if any(y.iloc[entrenamiento].nunique() < 2 for entrenamiento, _ in cv.split(y)):
        return modelo
    return CalibratedClassifierCV(modelo, method="sigmoid", cv=cv, ensemble=True)


def _probabilidades(
    modelo: object,
    x_entrenamiento: np.ndarray | pd.DataFrame,
    y: pd.Series,
    x_prueba: np.ndarray | pd.DataFrame,
) -> np.ndarray:
    """Ajusta un clasificador; con una sola clase, devuelve esa probabilidad constante."""
    if y.nunique() < 2:
        return np.full(len(x_prueba), float(y.iloc[0]))
    return modelo.fit(x_entrenamiento, y).predict_proba(x_prueba)[:, 1]


def _columnas_features(dataset: pd.DataFrame) -> list[str]:
    excluir = {"fecha", "corte", "sube_al_cierre", "ret_hasta_cierre"}
    return [c for c in dataset if c not in excluir and pd.api.types.is_numeric_dtype(dataset[c])]


def backtest_walk_forward(dataset: pd.DataFrame, inicio_prueba_dias: int = 250) -> pd.DataFrame:
    """Evalúa logística y LightGBM por meses sin que el entrenamiento vea el mes probado."""
    columnas_salida = [
        "fecha",
        "corte",
        "y",
        "p_logistica",
        "p_lgbm",
        "siempre_sube",
        "momentum",
        "reversion",
        "pliegue",
    ]
    if dataset.empty:
        return pd.DataFrame(columns=columnas_salida)
    datos = (
        dataset.dropna(subset=["fecha", "sube_al_cierre"])
        .sort_values(["fecha", "corte"])
        .reset_index(drop=True)
    )
    columnas = _columnas_features(datos)
    resultados: list[pd.DataFrame] = []
    for pliegue in generar_pliegues_mensuales(datos, inicio_prueba_dias):
        entrenamiento, prueba = datos.iloc[pliegue.entrenamiento], datos.iloc[pliegue.prueba]
        y_entrenamiento = entrenamiento["sube_al_cierre"].astype(int)
        x_entrenamiento, x_prueba = entrenamiento[columnas], prueba[columnas]
        p_logistica = _probabilidades(_modelo_logistico(), x_entrenamiento, y_entrenamiento, x_prueba)
        imputador = SimpleImputer(strategy="median", add_indicator=True).fit(x_entrenamiento)
        x_entrenamiento_lgbm = imputador.transform(x_entrenamiento)
        x_prueba_lgbm = imputador.transform(x_prueba)
        p_lgbm = _probabilidades(
            _calibrador_temporal(_modelo_lgbm(), y_entrenamiento),
            x_entrenamiento_lgbm,
            y_entrenamiento,
            x_prueba_lgbm,
        )
        parte = prueba.loc[:, ["fecha", "corte", "sube_al_cierre", "ret_desde_apertura"]].copy()
        parte.columns = ["fecha", "corte", "y", "ret_desde_apertura"]
        parte["p_logistica"], parte["p_lgbm"] = p_logistica, p_lgbm
        parte["siempre_sube"] = 1
        parte["momentum"] = (parte["ret_desde_apertura"] > 0).astype(int)
        parte["reversion"] = 1 - parte["momentum"]
        parte["pliegue"] = pliegue.etiqueta
        resultados.append(parte.drop(columns="ret_desde_apertura"))
    return pd.concat(resultados, ignore_index=True) if resultados else pd.DataFrame(columns=columnas_salida)


def _metricas_seguras(y: pd.Series, probabilidad: pd.Series) -> tuple[float, float]:
    """AUC y Brier, dejando AUC nulo cuando un grupo solo tiene una clase."""
    auc = float(roc_auc_score(y, probabilidad)) if y.nunique() == 2 else float("nan")
    return auc, float(brier_score_loss(y, probabilidad))


def resumen(predicciones: pd.DataFrame) -> pd.DataFrame:
    """Resume exactitud Wilson, calibración y rendimiento de predicciones confiadas."""
    columnas = [
        "corte",
        "modelo",
        "filas",
        "aciertos",
        "acierto",
        "ic95_inferior",
        "ic95_superior",
        "auc",
        "brier",
        "filas_confianza",
        "acierto_confianza",
        "cobertura_confianza",
    ]
    if predicciones.empty:
        return pd.DataFrame(columns=columnas)
    especificaciones = {
        "logistica": "p_logistica",
        "lgbm": "p_lgbm",
        "siempre_sube": "siempre_sube",
        "momentum": "momentum",
        "reversion": "reversion",
    }
    grupos: list[tuple[str, pd.DataFrame]] = [("Total", predicciones)]
    grupos.extend((str(corte), grupo) for corte, grupo in predicciones.groupby("corte", sort=True))
    filas: list[dict[str, object]] = []
    for corte, grupo in grupos:
        y = grupo["y"].astype(int)
        for modelo, columna in especificaciones.items():
            probabilidades = grupo[columna].astype(float)
            predichos = (probabilidades >= 0.5).astype(int)
            aciertos = int((predichos == y).sum())
            inferior, superior = intervalo_wilson(aciertos, len(grupo))
            confianza = (probabilidades >= 0.6) | (probabilidades <= 0.4)
            y_confiado, p_confiado = y.loc[confianza], probabilidades.loc[confianza]
            aciertos_confiados = int(((p_confiado >= 0.5).astype(int) == y_confiado).sum())
            fila: dict[str, object] = {
                "corte": corte,
                "modelo": modelo,
                "filas": len(grupo),
                "aciertos": aciertos,
                "acierto": aciertos / len(grupo),
                "ic95_inferior": inferior,
                "ic95_superior": superior,
                "filas_confianza": len(y_confiado),
                "acierto_confianza": aciertos_confiados / len(y_confiado) if len(y_confiado) else np.nan,
                "cobertura_confianza": len(y_confiado) / len(grupo),
            }
            if modelo in {"logistica", "lgbm"}:
                fila["auc"], fila["brier"] = _metricas_seguras(y, probabilidades)
            else:
                fila["auc"], fila["brier"] = np.nan, np.nan
            filas.append(fila)
    return pd.DataFrame(filas, columns=columnas)


def _porcentaje(valor: object) -> str:
    return "—" if pd.isna(valor) else f"{float(valor):.1%}"


def _tabla_markdown(tabla: pd.DataFrame) -> str:
    """Formatea la tabla principal sin depender de la dependencia opcional tabulate."""
    cabecera = "| Corte | Modelo | Filas | Acierto (IC 95 %) | AUC | Brier | Confianza | Cobertura |"
    separador = "|---|---|---:|---|---:|---:|---:|---:|"
    lineas = [cabecera, separador]
    for _, fila in tabla.iterrows():
        exactitud = (
            f"{_porcentaje(fila.acierto)} "
            f"({_porcentaje(fila.ic95_inferior)}–{_porcentaje(fila.ic95_superior)})"
        )
        lineas.append(
            f"| {fila.corte} | {fila.modelo} | {fila.filas} | {exactitud} | "
            f"{'—' if pd.isna(fila.auc) else f'{fila.auc:.3f}'} | "
            f"{'—' if pd.isna(fila.brier) else f'{fila.brier:.3f}'} | "
            f"{_porcentaje(fila.acierto_confianza)} | {_porcentaje(fila.cobertura_confianza)} |"
        )
    return "\n".join(lineas)


def escribir_reporte(destino: str | Path, metricas: pd.DataFrame) -> None:
    """Escribe el reporte y aplica la misma regla conservadora de selección del proyecto."""
    total = metricas.loc[metricas["corte"] == "Total"].copy()
    bases = total.loc[total["modelo"].isin({"siempre_sube", "momentum", "reversion"}), "acierto"]
    mejor_base = float(bases.max()) if not bases.empty else float("nan")
    conclusiones = []
    for modelo in ("logistica", "lgbm"):
        fila = total.loc[total["modelo"] == modelo]
        if fila.empty or not np.isfinite(mejor_base):
            estado = "NO SUPERA"
        else:
            estado = "SUPERA" if float(fila.iloc[0]["ic95_inferior"]) > mejor_base else "NO SUPERA"
        conclusiones.append(f"- {modelo}: **{estado}** a la mejor base ({_porcentaje(mejor_base)}).")
    contenido = "\n".join(
        [
            "# Backtest intradía de VOO",
            "",
            "Predice si VOO cerrará a las 16:00 ET por encima del precio disponible en cada corte.",
            "",
            "## Resultados",
            "",
            _tabla_markdown(metricas),
            "",
            "## Conclusión automática",
            "",
            "Un modelo solo supera una base cuando el límite inferior de su IC 95 % de Wilson "
            "supera el acierto puntual de la mejor base.",
            *conclusiones,
            "",
        ]
    )
    Path(destino).write_text(contenido, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    """Ejecuta el único comando disponible: el backtest sobre CSV locales."""
    parser = argparse.ArgumentParser(description="Backtest intradía de VOO")
    subcomandos = parser.add_subparsers(dest="comando", required=True)
    backtest = subcomandos.add_parser("backtest", help="ejecuta el backtest walk-forward")
    backtest.add_argument("--datos", required=True, help="directorio que contiene los CSV")
    backtest.add_argument("--salida", required=True, help="archivo Markdown a escribir")
    argumentos = parser.parse_args(argv)
    datos = cargar_csv(argumentos.datos)
    dataset = construir_dataset(datos["voo_1h"], datos["es_1h"], datos["vix_1h"])
    predicciones = backtest_walk_forward(dataset)
    escribir_reporte(argumentos.salida, resumen(predicciones))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
