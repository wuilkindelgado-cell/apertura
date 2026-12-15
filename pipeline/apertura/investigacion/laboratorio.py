"""Laboratorio honesto y reproducible para hipótesis sobre SPY y VOO.

Las filas están fechadas en el instante de decisión (el cierre de ``fecha``).
Por ello, ninguna columna de características usa una observación posterior a
esa fecha. Los objetivos pertenecen siempre a la siguiente sesión.
"""

from __future__ import annotations

import argparse
import math
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, LGBMRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression, Ridge
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from apertura.modelo.backtest import intervalo_wilson

SEMILLA = 42
ACTIVOS_OTROS = ("tnx", "hyg", "tlt", "gld", "uup", "n225", "sx5e")


def leer_csv_mercado(ruta: Path) -> pd.DataFrame:
    """Lee un CSV de yfinance, incluso si tiene líneas previas al encabezado."""
    lineas = ruta.read_text(encoding="utf-8-sig").splitlines()
    inicio = next(
        (i for i, linea in enumerate(lineas[:15]) if "Open" in linea),
        None,
    )
    if inicio is None:
        raise ValueError(f"No se encontró encabezado OHLC en {ruta}")
    datos = pd.read_csv(ruta, skiprows=inicio)
    fecha = datos.columns[0]
    datos = datos.rename(columns={fecha: "fecha"})
    tiene_zona = datos["fecha"].astype(str).str.contains(r"[+-]\d{2}:\d{2}$", regex=True).any()
    datos["fecha"] = pd.to_datetime(datos["fecha"], errors="coerce", utc=tiene_zona)
    for columna in ("Open", "High", "Low", "Close", "Adj Close", "Volume"):
        if columna in datos:
            datos[columna] = pd.to_numeric(datos[columna], errors="coerce")
    return datos.dropna(subset=["fecha"]).sort_values("fecha").reset_index(drop=True)


def _diario(ruta: Path, activo: str) -> pd.DataFrame:
    """Carga una serie diaria y normaliza su fecha a día bursátil local."""
    tabla = leer_csv_mercado(ruta / f"{activo}_1d.csv")
    tabla["fecha"] = pd.to_datetime(tabla["fecha"]).dt.tz_localize(None).dt.normalize()
    return tabla.drop_duplicates("fecha", keep="last").set_index("fecha").sort_index()


def apertura_ajustada(tabla: pd.DataFrame) -> pd.Series:
    """Apertura ajustada por dividendos, compatible con ``Adj Close`` de Yahoo."""
    return tabla["Open"] * tabla["Adj Close"] / tabla["Close"].replace(0, np.nan)


def _parkinson(tabla: pd.DataFrame, ventana: int) -> pd.Series:
    """Volatilidad realizada Parkinson anualizada solo con días ya cerrados."""
    log_hl = np.log(tabla["High"] / tabla["Low"].replace(0, np.nan))
    return np.sqrt((log_hl.pow(2).rolling(ventana).mean()) / (4 * math.log(2)))


def _siguiente_sesion(fecha: pd.Series) -> pd.Series:
    """Devuelve la sesión siguiente; la final queda nula porque no se conoce."""
    return fecha.shift(-1)


def construir_e1(datos: Path) -> pd.DataFrame:
    """Construye E1/E2; cada feature de una fila usa exclusivamente fecha <= t."""
    spy = _diario(datos, "spy").copy()
    salida = pd.DataFrame(index=spy.index)
    salida.index.name = "fecha"
    adj_open = apertura_ajustada(spy)
    salida["spy_intradia"] = spy["Close"] / spy["Open"] - 1
    for ventana in (1, 5, 20):
        salida[f"spy_ret_{ventana}"] = spy["Adj Close"].pct_change(ventana)
    salida["spy_dist_ma200"] = spy["Adj Close"] / spy["Adj Close"].rolling(200).mean() - 1
    for ventana in (5, 20):
        salida[f"spy_parkinson_{ventana}"] = _parkinson(spy, ventana)
    salida["spy_cierre_rango"] = (spy["Close"] - spy["Low"]) / (spy["High"] - spy["Low"]).replace(0, np.nan)
    salida["spy_volumen_rel20"] = spy["Volume"] / spy["Volume"].rolling(20).mean()

    vix = _diario(datos, "vix")
    salida["vix_nivel"] = vix["Close"].reindex(salida.index).ffill()
    salida["vix_cambio_1"] = vix["Close"].pct_change().reindex(salida.index).ffill()
    cambios_vix = vix["Close"].pct_change()
    salida["vix_salto"] = (
        (cambios_vix > 2 * cambios_vix.rolling(60).std()).astype(float).reindex(salida.index).ffill()
    )
    for nombre, denominador, etiqueta in (("vix3m", "vix", "vix_vix3m"), ("vix9d", "vix", "vix9d_vix")):
        otra = _diario(datos, nombre)["Close"]
        base = vix["Close"] if denominador == "vix" else otra
        salida[etiqueta] = (otra / base).reindex(salida.index).ffill()

    for activo in ACTIVOS_OTROS:
        serie = _diario(datos, activo)["Close"]
        cambio = serie.diff() if activo == "tnx" else serie.pct_change()
        # ffill alinea por calendario y jamás toma la fila siguiente del activo.
        salida[f"otros_{activo}"] = cambio.reindex(salida.index).ffill()

    siguiente = _siguiente_sesion(pd.Series(salida.index, index=salida.index))
    salida["fecha_objetivo"] = siguiente.to_numpy()
    siguiente_idx = pd.DatetimeIndex(siguiente.dropna())
    apertura_sig = adj_open.reindex(siguiente_idx).to_numpy()
    cierre_hoy = spy["Adj Close"].reindex(salida.index).to_numpy()
    salida["gap"] = np.nan
    valido = siguiente.notna().to_numpy()
    salida.loc[valido, "gap"] = apertura_sig / cierre_hoy[valido] - 1
    salida["y"] = (salida["gap"] > 0).astype(float)
    salida.loc[~valido, "y"] = np.nan
    salida["gap_ayer"] = salida["gap"].shift(1)

    objetivo = pd.DatetimeIndex(siguiente)
    salida["cal_dow"] = objetivo.day_of_week
    salida["cal_mes"] = objetivo.month
    salida["cal_dias_naturales"] = (objetivo - salida.index).days
    salida["cal_vencimiento"] = [
        float(_semana_tercer_viernes(x)) if pd.notna(x) else np.nan for x in objetivo
    ]
    salida["cal_cambio_mes"] = _cambio_mes(pd.DatetimeIndex(salida.index), objetivo)

    # Objetivos E2 de la sesión siguiente: no se vuelven features.
    salida["caida"] = spy["Low"].reindex(objetivo).to_numpy() / spy["Open"].reindex(objetivo).to_numpy() - 1
    salida["subida"] = spy["High"].reindex(objetivo).to_numpy() / spy["Open"].reindex(objetivo).to_numpy() - 1
    salida["log_rango"] = np.log(
        spy["High"].reindex(objetivo).to_numpy() / spy["Low"].reindex(objetivo).to_numpy()
    )
    rango_hoy = np.log(spy["High"] / spy["Low"].replace(0, np.nan))
    salida["har_1"] = rango_hoy
    salida["har_5"] = rango_hoy.rolling(5).mean()
    salida["har_22"] = rango_hoy.rolling(22).mean()
    salida["close_objetivo"] = spy["Close"].reindex(objetivo).to_numpy()
    salida["close_objetivo_5"] = spy["Close"].shift(-5).reindex(objetivo).to_numpy()
    salida["close_objetivo_20"] = spy["Close"].shift(-20).reindex(objetivo).to_numpy()
    salida["open_objetivo"] = spy["Open"].reindex(objetivo).to_numpy()
    return salida.reset_index()


def _semana_tercer_viernes(fecha: pd.Timestamp) -> bool:
    """Indica si una fecha cae en la semana calendario del tercer viernes."""
    primero = fecha.replace(day=1)
    tercer_viernes = primero + pd.Timedelta(days=(4 - primero.weekday()) % 7 + 14)
    return fecha.to_period("W-FRI") == tercer_viernes.to_period("W-FRI")


def _cambio_mes(fechas: pd.DatetimeIndex, objetivo: pd.DatetimeIndex) -> np.ndarray:
    """Marca último día de sesión o primeros tres, usando las sesiones observadas."""
    resultado = np.zeros(len(fechas), dtype=float)
    for i, (hoy, manana) in enumerate(zip(fechas, objetivo, strict=False)):
        if pd.isna(manana):
            resultado[i] = np.nan
            continue
        ultimo = hoy.month != manana.month
        primeras = sum(d.month == manana.month for d in fechas[: i + 2][-4:]) <= 3
        resultado[i] = float(ultimo or primeras)
    return resultado


def columnas_features(tabla: pd.DataFrame) -> list[str]:
    """Lista solo entradas numéricas de E1, dejando objetivos fuera del modelo."""
    excluir = {
        "fecha",
        "fecha_objetivo",
        "gap",
        "y",
        "gap_ayer",
        "caida",
        "subida",
        "log_rango",
        "close_objetivo",
        "close_objetivo_5",
        "close_objetivo_20",
        "open_objetivo",
        "har_1",
        "har_5",
        "har_22",
    }
    return [c for c in tabla if c not in excluir and pd.api.types.is_numeric_dtype(tabla[c])]


def pliegues_anuales(tabla: pd.DataFrame, inicio: int = 2005) -> Iterable[tuple[int, np.ndarray, np.ndarray]]:
    """Pliegues expansivos: entrenamiento anterior al 1 de enero de prueba."""
    fechas = pd.to_datetime(tabla["fecha"])
    for ano in range(inicio, int(fechas.max().year) + 1):
        prueba = np.flatnonzero(fechas.dt.year.eq(ano))
        entrenar = np.flatnonzero(fechas < pd.Timestamp(ano, 1, 1))
        if len(prueba) and len(entrenar):
            yield ano, entrenar, prueba


def _logistica() -> Pipeline:
    return Pipeline(
        [
            ("imputar", SimpleImputer(strategy="median", add_indicator=True)),
            ("escalar", StandardScaler()),
            ("modelo", LogisticRegression(C=0.1, max_iter=2000, random_state=SEMILLA)),
        ]
    )


def _lgbm_clasificador() -> Pipeline:
    return Pipeline(
        [
            ("imputar", SimpleImputer(strategy="median", add_indicator=True)),
            (
                "modelo",
                LGBMClassifier(
                    n_estimators=200,
                    learning_rate=0.03,
                    num_leaves=15,
                    min_child_samples=50,
                    random_state=SEMILLA,
                    n_jobs=2,
                    verbosity=-1,
                ),
            ),
        ]
    )


def _lgbm_regresor(**extra: object) -> Pipeline:
    return Pipeline(
        [
            ("imputar", SimpleImputer(strategy="median", add_indicator=True)),
            (
                "modelo",
                LGBMRegressor(
                    n_estimators=200,
                    learning_rate=0.03,
                    num_leaves=15,
                    min_child_samples=50,
                    random_state=SEMILLA,
                    n_jobs=2,
                    verbosity=-1,
                    **extra,
                ),
            ),
        ]
    )


def cuantiles_escalados(
    caida_entrenamiento: pd.Series,
    subida_entrenamiento: pd.Series,
    volatilidad_entrenamiento: np.ndarray,
    volatilidad_prueba: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Escala cuantiles empíricos usando únicamente el pliegue de entrenamiento."""
    q_caida = np.nanquantile(caida_entrenamiento / volatilidad_entrenamiento, 0.2)
    q_subida = np.nanquantile(subida_entrenamiento / volatilidad_entrenamiento, 0.8)
    return q_caida * volatilidad_prueba, q_subida * volatilidad_prueba


def _metricas_clasificacion(tabla: pd.DataFrame, prob: str, pred: str) -> dict[str, float]:
    """Calcula métricas de clasificación y Wilson sin ocultar ningún día."""
    y = tabla["y"].astype(int)
    aciertos = int((tabla[pred].astype(int) == y).sum())
    lo, hi = intervalo_wilson(aciertos, len(tabla))
    return {
        "n": len(tabla),
        "acierto": aciertos / len(tabla),
        "wilson_lo": lo,
        "wilson_hi": hi,
        "auc": float(roc_auc_score(y, tabla[prob])) if y.nunique() == 2 else np.nan,
        "brier": float(brier_score_loss(y, tabla[prob])),
    }


def ejecutar_e1(tabla: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Ejecuta clasificación, ablación y regresión de hueco de E1."""
    datos = tabla.dropna(subset=["gap", "y"]).reset_index(drop=True)
    features = columnas_features(datos)
    grupos = {
        "spy": [c for c in features if c.startswith("spy_")],
        "vix": [c for c in features if c.startswith("vix_")],
        "otros activos": [c for c in features if c.startswith("otros_")],
        "calendario": [c for c in features if c.startswith("cal_")],
    }
    partes: list[pd.DataFrame] = []
    ablaciones: list[pd.DataFrame] = []
    regresion: list[pd.DataFrame] = []
    for ano, idx_train, idx_test in pliegues_anuales(datos):
        train, test = datos.iloc[idx_train], datos.iloc[idx_test]
        xtr, xte = train[features], test[features]
        for nombre, modelo in (("logística", _logistica()), ("lightgbm", _lgbm_clasificador())):
            modelo.fit(xtr, train["y"])
            pieza = test[["fecha", "y", "gap", "gap_ayer", "spy_intradia"]].copy()
            pieza["año"], pieza["modelo"] = ano, nombre
            pieza["prob"] = modelo.predict_proba(xte)[:, 1]
            pieza["pred"] = (pieza["prob"] >= 0.5).astype(int)
            partes.append(pieza)
        for nombre, cols in grupos.items():
            modelo = _logistica().fit(train[cols], train["y"])
            pieza = test[["fecha", "y"]].copy()
            pieza["año"], pieza["grupo"] = ano, nombre
            pieza["prob"] = modelo.predict_proba(test[cols])[:, 1]
            pieza["pred"] = (pieza["prob"] >= 0.5).astype(int)
            ablaciones.append(pieza)
        for nombre, modelo in (
            ("ridge", Pipeline([("imp", SimpleImputer(strategy="median")), ("m", Ridge(1.0))])),
            ("lightgbm", _lgbm_regresor()),
        ):
            modelo.fit(xtr, train["gap"])
            pieza = test[["fecha", "gap"]].copy()
            pieza["año"], pieza["modelo"] = ano, nombre
            pieza["pred"] = modelo.predict(xte)
            pieza["media_train"] = train["gap"].mean()
            regresion.append(pieza)
    return (
        pd.concat(partes, ignore_index=True),
        pd.concat(ablaciones, ignore_index=True),
        pd.concat(regresion, ignore_index=True),
    )


def resumen_clasificacion(pred: pd.DataFrame) -> pd.DataFrame:
    """Resume total y anual, incluidas las líneas base y días de confianza."""
    filas: list[dict[str, object]] = []
    for (modelo, periodo), g in pred.assign(periodo=pred["año"]).groupby(["modelo", "periodo"]):
        filas.append({"modelo": modelo, "periodo": periodo, **_fila_clasificacion(g)})
    for modelo, g in pred.groupby("modelo"):
        filas.append({"modelo": modelo, "periodo": "Total", **_fila_clasificacion(g)})
    return pd.DataFrame(filas)


def _fila_clasificacion(g: pd.DataFrame) -> dict[str, float]:
    temporal = g.copy()
    temporal["base_sube"] = 1
    temporal["base_reversion"] = (temporal["spy_intradia"] < 0).astype(int)
    temporal["base_ayer"] = (temporal["gap_ayer"] > 0).astype(int)
    metricas = _metricas_clasificacion(temporal, "prob", "pred")
    confianza = temporal.loc[(temporal["prob"] >= 0.6) | (temporal["prob"] <= 0.4)]
    base_conf = (confianza["y"].astype(int) == 1).mean() if len(confianza) else np.nan
    return {
        **metricas,
        "base_siempre_sube": (temporal["y"] == 1).mean(),
        "base_reversion": (temporal["base_reversion"] == temporal["y"]).mean(),
        "base_ayer": (temporal["base_ayer"] == temporal["y"]).mean(),
        "conf_cobertura": len(confianza) / len(temporal),
        "conf_acierto": (confianza["pred"] == confianza["y"]).mean() if len(confianza) else np.nan,
        "conf_base_sube": base_conf,
    }


def ejecutar_e2(tabla: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Evalúa modelos de rango y cuantiles calibrados por proporción histórica."""
    datos = tabla.dropna(subset=["log_rango", "caida", "subida"]).reset_index(drop=True)
    todas = columnas_features(datos) + ["har_1", "har_5", "har_22"]
    har = ["har_1", "har_5", "har_22"]
    har_vix = har + ["vix_nivel", "vix_vix3m"]
    predicciones: list[pd.DataFrame] = []
    cuantiles: list[pd.DataFrame] = []
    for ano, itrain, itest in pliegues_anuales(datos):
        train, test = datos.iloc[itrain], datos.iloc[itest]
        modelos: dict[str, tuple[object | None, list[str] | None]] = {
            "rango ayer": (None, None),
            "media 20": (None, None),
            "har": (Pipeline([("imp", SimpleImputer(strategy="median")), ("m", LinearRegression())]), har),
            "har + vix": (
                Pipeline([("imp", SimpleImputer(strategy="median")), ("m", LinearRegression())]),
                har_vix,
            ),
            "lightgbm": (_lgbm_regresor(), todas),
        }
        por_modelo: dict[str, np.ndarray] = {
            "rango ayer": test["har_1"].to_numpy(),
            "media 20": test["har_5"].to_numpy(),
        }
        pred_train: dict[str, np.ndarray] = {
            "rango ayer": train["har_1"].to_numpy(),
            "media 20": train["har_5"].to_numpy(),
        }
        for nombre, (modelo, cols) in modelos.items():
            if modelo is not None and cols is not None:
                modelo.fit(train[cols], train["log_rango"])
                por_modelo[nombre] = modelo.predict(test[cols])
                pred_train[nombre] = modelo.predict(train[cols])
        for nombre, pred_prueba in por_modelo.items():
            cuant = test[
                [
                    "fecha",
                    "caida",
                    "subida",
                    "open_objetivo",
                    "close_objetivo",
                    "close_objetivo_5",
                    "close_objetivo_20",
                ]
            ].copy()
            cuant["año"], cuant["modelo"] = ano, nombre
            volatilidad_train = np.exp(pred_train[nombre])
            volatilidad_prueba = np.exp(pred_prueba)
            cuant["q20_caida"], cuant["q80_subida"] = cuantiles_escalados(
                train["caida"], train["subida"], volatilidad_train, volatilidad_prueba
            )
            cuantiles.append(cuant)
        for nombre, valores in por_modelo.items():
            pieza = test[["fecha", "log_rango"]].copy()
            pieza["año"], pieza["modelo"], pieza["pred"] = ano, nombre, valores
            pieza["media_train"] = train["log_rango"].mean()
            predicciones.append(pieza)
    pred = pd.concat(predicciones, ignore_index=True)
    return pred, pd.concat(cuantiles, ignore_index=True), datos


def resumen_regresion(pred: pd.DataFrame, objetivo: str) -> pd.DataFrame:
    """R² OOS versus media de cada entrenamiento, MAE y correlación."""
    filas = []
    for (modelo, periodo), g in pred.assign(periodo=pred.get("año", "Total")).groupby(["modelo", "periodo"]):
        filas.append(_fila_regresion(g, objetivo, modelo, periodo))
    for modelo, g in pred.groupby("modelo"):
        filas.append(_fila_regresion(g, objetivo, modelo, "Total"))
    return pd.DataFrame(filas)


def _fila_regresion(g: pd.DataFrame, objetivo: str, modelo: str, periodo: object) -> dict[str, object]:
    y = g[objetivo].to_numpy()
    pred = g["pred"].to_numpy()
    sse = np.sum((y - pred) ** 2)
    sst = np.sum((y - g["media_train"].to_numpy()) ** 2)
    return {
        "modelo": modelo,
        "periodo": periodo,
        "n": len(g),
        "r2": 1 - sse / sst if sst else np.nan,
        "mae": np.mean(np.abs(y - pred)),
        "correlacion": float(np.corrcoef(y, pred)[0, 1]) if len(g) > 1 else np.nan,
    }


def evaluar_compra(cuant: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Mide la orden límite y sus retornos contra apertura en iguales y todos los días."""
    q = cuant.copy()
    q["llena"] = q["caida"] <= q["q20_caida"]
    q["precio_limite"] = q["open_objetivo"] * (1 + q["q20_caida"])
    q["ret_0_limite"] = q["close_objetivo"] / q["precio_limite"] - 1
    q["ret_5_limite"] = q["close_objetivo_5"] / q["precio_limite"] - 1
    q["ret_20_limite"] = q["close_objetivo_20"] / q["precio_limite"] - 1
    for h in (0, 5, 20):
        q[f"ret_{h}_open"] = q[f"close_objetivo{'' if h == 0 else '_' + str(h)}"] / q["open_objetivo"] - 1
    filas = []
    for periodo, g in list(q.groupby("año")) + [("Total", q)]:
        llenas = g[g["llena"]]
        fila: dict[str, object] = {
            "periodo": periodo,
            "n": len(g),
            "llena": g["llena"].mean(),
            "descuento": (-g.loc[g["llena"], "q20_caida"]).mean(),
        }
        for h in (0, 5, 20):
            fila[f"limite_{h}"] = llenas[f"ret_{h}_limite"].mean()
            fila[f"open_mismos_{h}"] = llenas[f"ret_{h}_open"].mean()
            fila[f"open_todos_{h}"] = g[f"ret_{h}_open"].mean()
        filas.append(fila)
    cobertura = (
        q.assign(excede=q["caida"] <= q["q20_caida"])
        .groupby("año")
        .agg(n=("caida", "size"), cobertura=("excede", "mean"))
        .reset_index()
    )
    return pd.DataFrame(filas), cobertura


def ejecutar_e3(datos: Path) -> pd.DataFrame:
    """Compara el futuro ES disponible a distintas horas preapertura."""
    es = leer_csv_mercado(datos / "es_1h_ext.csv")
    fechas = pd.to_datetime(es["fecha"], utc=True).dt.tz_convert("America/New_York")
    es = es.assign(
        instante=fechas,
        dia=fechas.dt.tz_localize(None).dt.normalize(),
        hora=fechas.dt.hour,
    )
    spy = _diario(datos, "spy")
    adj_open = apertura_ajustada(spy)
    filas = []
    sesiones = spy.index
    for i in range(1, len(sesiones)):
        anterior, dia = sesiones[i - 1], sesiones[i]
        previo = es.loc[(es["dia"] == anterior) & (es["hora"] == 15), "Close"]
        if previo.empty:
            continue
        gap = adj_open.loc[dia] / spy.loc[anterior, "Adj Close"] - 1
        for h in (4, 6, 7, 8, 9):
            actual = es.loc[(es["dia"] == dia) & (es["hora"] == h - 1), "Close"]
            if not actual.empty:
                filas.append(
                    {"fecha": dia, "hora": h, "ret_es": actual.iloc[-1] / previo.iloc[-1] - 1, "gap": gap}
                )
    datos_e3 = pd.DataFrame(filas)
    salida = []
    for hora, g in datos_e3.groupby("hora"):
        coincide = np.sign(g["ret_es"]) == np.sign(g["gap"])
        lo, hi = intervalo_wilson(int(coincide.sum()), len(g))
        pendiente = np.polyfit(g["ret_es"], g["gap"], 1)[0] if len(g) > 1 else np.nan
        salida.append(
            {
                "hora": hora,
                "n": len(g),
                "acierto": coincide.mean(),
                "wilson_lo": lo,
                "wilson_hi": hi,
                "correlacion": g["ret_es"].corr(g["gap"]),
                "pendiente": pendiente,
            }
        )
    return pd.DataFrame(salida)


def ejecutar_e4(intradia: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Evalúa reversión a las 15:30 ET con VOO, por año y tercil previo."""
    ruta = intradia / "voo_1h.csv"
    tabla = leer_csv_mercado(ruta)
    instante = pd.to_datetime(tabla["fecha"], utc=True).dt.tz_convert("America/New_York")
    tabla = tabla.assign(
        instante=instante,
        dia=instante.dt.tz_localize(None).dt.normalize(),
        hora=instante.dt.strftime("%H:%M"),
    )
    filas = []
    for dia, g in tabla.groupby("dia"):
        g = g.sort_values("instante")
        corte = g[g["hora"] == "14:30"]
        cierre = g[g["hora"] == "15:30"]
        if corte.empty or cierre.empty:
            continue
        previo = corte.iloc[-1]
        final = cierre.iloc[-1]
        desde_open = previo["Close"] / g.iloc[0]["Open"] - 1
        ultima_hora = previo["Close"] / previo["Open"] - 1
        filas.append(
            {
                "fecha": dia,
                "año": dia.year,
                "desde_apertura": desde_open,
                "ultima_hora": ultima_hora,
                "cierre_sube": int(final["Close"] >= previo["Close"]),
            }
        )
    base = pd.DataFrame(filas).sort_values("fecha").reset_index(drop=True)
    resultados = []
    for regla in ("desde_apertura", "ultima_hora"):
        pred = (base[regla] < 0).astype(int)
        trabajo = base.assign(regla=regla, pred=pred, abs_mov=base[regla].abs())
        terciles = []
        for i in range(len(trabajo)):
            previo = trabajo.loc[: i - 1, "abs_mov"].dropna()
            con_actual = pd.concat([previo, pd.Series([trabajo.loc[i, "abs_mov"]])], ignore_index=True)
            tercil = pd.qcut(con_actual, 3, labels=False, duplicates="drop").iloc[-1]
            terciles.append(tercil if len(previo) >= 30 else np.nan)
        trabajo["tercil"] = terciles
        resultados.append(trabajo)
    combinado = pd.concat(resultados, ignore_index=True)
    filas_resumen = []
    for (regla, periodo), g in combinado.groupby(["regla", "año"]):
        filas_resumen.append(_fila_e4(g, regla, periodo, "total"))
    for (regla, tercil), g in combinado.dropna(subset=["tercil"]).groupby(["regla", "tercil"]):
        filas_resumen.append(_fila_e4(g, regla, "Total", f"tercil {int(tercil) + 1}"))
    for regla, g in combinado.groupby("regla"):
        filas_resumen.append(_fila_e4(g, regla, "Total", "total"))
    return pd.DataFrame(filas_resumen), combinado


def _fila_e4(g: pd.DataFrame, regla: str, periodo: object, tramo: str) -> dict[str, object]:
    aciertos = int((g["pred"] == g["cierre_sube"]).sum())
    lo, hi = intervalo_wilson(aciertos, len(g))
    return {
        "regla": regla,
        "periodo": periodo,
        "tramo": tramo,
        "n": len(g),
        "acierto": aciertos / len(g),
        "wilson_lo": lo,
        "wilson_hi": hi,
    }


def _fmt(valor: object, pct: bool = False) -> str:
    if pd.isna(valor):
        return "—"
    return (
        f"{float(valor) * 100:.1f}%"
        if pct
        else (f"{float(valor):.3f}" if isinstance(valor, (float, np.floating)) else str(valor))
    )


def tabla_md(tabla: pd.DataFrame, porcentajes: set[str] | None = None) -> str:
    """Convierte una tabla pequeña a Markdown sin dependencia tabulate."""
    if tabla.empty:
        return "Sin observaciones.\n"
    porcentajes = porcentajes or set()
    columnas = list(tabla.columns)
    filas = [
        [_fmt(v, c in porcentajes) for c, v in zip(columnas, fila, strict=False)]
        for fila in tabla.itertuples(index=False, name=None)
    ]
    ancho = [max(len(c), *(len(f[i]) for f in filas)) for i, c in enumerate(columnas)]

    def linea(valores: list[str]) -> str:
        return "| " + " | ".join(v.ljust(ancho[i]) for i, v in enumerate(valores)) + " |"

    return "\n".join([linea(columnas), linea(["-" * a for a in ancho]), *(linea(f) for f in filas)]) + "\n"


def escribir_reporte(
    salida: Path,
    e1: tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame],
    e2: tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame],
    e3: pd.DataFrame,
    e4: pd.DataFrame,
) -> None:
    """Escribe el informe final con una interpretación deliberadamente prudente."""
    pred1, abl, reg1 = e1
    resumen1 = resumen_clasificacion(pred1)
    resumen_abl = pd.DataFrame(
        [{"grupo": grupo, **_metricas_clasificacion(g, "prob", "pred")} for grupo, g in abl.groupby("grupo")]
    )
    resumen_reg1 = resumen_regresion(reg1, "gap")
    pred2, cuant, _ = e2
    resumen2 = resumen_regresion(pred2, "log_rango")
    mejor = resumen2[resumen2["periodo"] == "Total"].sort_values("r2", ascending=False).iloc[0]
    cuant_mejor = cuant[cuant["modelo"] == mejor["modelo"]].copy()
    compra, cobertura = evaluar_compra(cuant_mejor)
    logistica = resumen1[(resumen1["modelo"] == "logística") & (resumen1["periodo"] == "Total")].iloc[0]
    mejor_base = max(logistica["base_siempre_sube"], logistica["base_reversion"], logistica["base_ayer"])
    supera_dir = logistica["wilson_lo"] > mejor_base
    supera_vol = mejor["r2"] > 0.02
    texto = [
        "# Laboratorio reproducible SPY/VOO",
        "",
        "Datos diarios y horarios locales; evaluación walk-forward anual. "
        "Las variables se calculan al cierre de t y los objetivos corresponden a t+1.",
        "",
        "## E1. Hueco nocturno de SPY",
        "",
        "Clasificación (acierto, IC Wilson 95 %, AUC y Brier):",
        "",
        tabla_md(
            resumen1,
            {
                "acierto",
                "wilson_lo",
                "wilson_hi",
                "auc",
                "brier",
                "base_siempre_sube",
                "base_reversion",
                "base_ayer",
                "conf_cobertura",
                "conf_acierto",
                "conf_base_sube",
            },
        ),
        "",
        "Ablación logística por bloque de variables:",
        "",
        tabla_md(resumen_abl, {"acierto", "wilson_lo", "wilson_hi", "auc", "brier"}),
        "",
        "Tamaño del hueco (R² contra la media histórica):",
        "",
        tabla_md(resumen_reg1, {"r2", "mae", "correlacion"}),
        "",
        "## E2. Rango de la sesión siguiente",
        "",
        tabla_md(resumen2, {"r2", "mae", "correlacion"}),
        "",
        f"El modelo seleccionado por R² total fue **{mejor['modelo']}**. "
        "Sus cuantiles usan cuantiles empíricos del cociente caída/subida sobre "
        "volatilidad prevista, recalculados solo con cada entrenamiento.",
        "",
        "Cobertura de caída por debajo del precio límite (objetivo: ~20 %):",
        "",
        tabla_md(cobertura, {"cobertura"}),
        "",
        "Orden límite y comparación de retornos (0, 5 y 20 sesiones):",
        "",
        tabla_md(compra, {c for c in compra.columns if c not in {"periodo", "n"}}),
        "",
        "## E3. Premarket ES",
        "",
        tabla_md(e3, {"acierto", "wilson_lo", "wilson_hi", "correlacion", "pendiente"}),
        "",
        "## E4. Reversión de última hora de VOO",
        "",
        tabla_md(e4, {"acierto", "wilson_lo", "wilson_hi"}),
        "",
        "## Conclusiones",
        "",
        "- Dirección nocturna: "
        + (
            "supera de forma estadísticamente prudente a siempre-sube."
            if supera_dir
            else "no demuestra superar a siempre-sube con el límite inferior de Wilson."
        ),
        "- Tamaño/rango: "
        + (
            "hay R² fuera de muestra positivo apreciable."
            if supera_vol
            else "no hay evidencia clara de R² fuera de muestra útil."
        ),
        "- Los cuantiles y la orden límite son una descripción histórica, no una recomendación "
        "de inversión; revisar cobertura por año antes de usarla.",
        "- La reversión intradía solo es estable si sus años y terciles mantienen IC Wilson por "
        "encima de azar; la tabla muestra si ocurre, sin inferirlo de un solo año.",
    ]
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text("\n".join(texto), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    """Ejecuta los cuatro experimentos y deja un único informe Markdown."""
    parser = argparse.ArgumentParser(description="Laboratorio reproducible SPY/VOO")
    parser.add_argument("--datos", type=Path, required=True)
    parser.add_argument("--intradia", type=Path, required=True)
    parser.add_argument("--salida", type=Path, required=True)
    args = parser.parse_args(argv)
    dataset = construir_e1(args.datos)
    e1 = ejecutar_e1(dataset)
    e2 = ejecutar_e2(dataset)
    e3 = ejecutar_e3(args.datos)
    e4, _ = ejecutar_e4(args.intradia)
    escribir_reporte(args.salida, e1, e2, e3, e4)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
