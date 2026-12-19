"""Predicción de cómo cierra VOO frente al cierre de ayer (ADR-030).

Antes de abrir, parte del movimiento de los futuros; con la bolsa abierta, del precio del momento.
En ambos casos la pregunta es la misma: ¿lo que VOO lleva ganado o perdido alcanza para terminar
el día arriba o abajo? Se responde comparando ese movimiento con lo que VOO suele moverse (HAR + VIX).

``python -m apertura.modelo.cierre medir --salida <carpeta>`` descarga los datos, hace el backtest
*walk-forward* y vuelve a escribir ``cierre.json``, los coeficientes que usa producción.
"""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from apertura.modelo.backtest import intervalo_wilson

REGISTRO = logging.getLogger(__name__)
ZONA_ET = "America/New_York"
VERSION = "cierre-v1"
RUTA_COEFICIENTES = Path(__file__).with_name("cierre.json")
# Por debajo de esta confianza el backtest no acierta más que una moneda: no se da señal.
CONFIANZA_MINIMA = 0.60
MINIMO_ENTRENAMIENTO = 250
HORAS_SESION = (10.5, 11.5, 12.5, 13.5, 14.5, 15.5)
HORA_PREMARKET = 9.0


@dataclass(frozen=True)
class PrediccionCierre:
    """Probabilidad, dirección y rango del cierre en % frente al cierre de ayer."""

    prob_alza: float
    direccion: str
    variacion_pct: float
    bajo_pct: float
    alto_pct: float
    acierto: float


def direccion_segura(prob_alza: float, minimo: float = CONFIANZA_MINIMA) -> str:
    """Da una dirección solo si la confianza alcanza el mínimo."""
    if max(prob_alza, 1 - prob_alza) < minimo:
        return "neutral"
    return "alza" if prob_alza > 0.5 else "baja"


def _logistica(valor: float) -> float:
    return float(1 / (1 + np.exp(-np.clip(valor, -30, 30))))


@lru_cache(maxsize=1)
def cargar_coeficientes() -> dict[str, object]:
    return json.loads(RUTA_COEFICIENTES.read_text(encoding="utf-8"))


def _interpolar(puntos: list[dict[str, float]], hora: float) -> dict[str, float]:
    """Coeficientes para una hora intermedia; fuera de los extremos usa el más cercano."""
    horas = [p["hora"] for p in puntos]
    campos = set(puntos[0]) - {"hora"}
    return {campo: float(np.interp(hora, horas, [p[campo] for p in puntos])) for campo in campos}


def predecir_cierre(
    variacion_actual: float,
    movimiento_tipico: float,
    hora_et: float,
    coeficientes: dict[str, object] | None = None,
) -> PrediccionCierre:
    """Predice el cierre a partir de fracciones (0.01 = 1 %) y la hora de Nueva York en decimal."""
    if not np.isfinite(variacion_actual) or not np.isfinite(movimiento_tipico) or movimiento_tipico <= 0:
        raise ValueError("Faltan la variación actual o el movimiento típico para predecir el cierre")
    c = _interpolar((coeficientes or cargar_coeficientes())["horas"], hora_et)
    prob = _logistica(c["a"] + c["b"] * variacion_actual / movimiento_tipico)
    return PrediccionCierre(
        prob_alza=prob,
        direccion=direccion_segura(prob),
        variacion_pct=100 * (variacion_actual + c["q50"] * movimiento_tipico),
        bajo_pct=100 * (variacion_actual + c["q10"] * movimiento_tipico),
        alto_pct=100 * (variacion_actual + c["q90"] * movimiento_tipico),
        acierto=c["acierto"],
    )


def predecir_cierre_nocturno(movimiento_tipico: float) -> PrediccionCierre:
    """La noche anterior no hay dirección fiable: solo la frecuencia histórica y el rango."""
    if not np.isfinite(movimiento_tipico) or movimiento_tipico <= 0:
        raise ValueError("Falta el movimiento típico para predecir el cierre")
    c = cargar_coeficientes()["nocturna"]
    return PrediccionCierre(
        prob_alza=c["siempre_sube"],
        direccion="neutral",
        variacion_pct=100 * c["q50"] * movimiento_tipico,
        bajo_pct=100 * c["q10"] * movimiento_tipico,
        alto_pct=100 * c["q90"] * movimiento_tipico,
        acierto=c["siempre_sube"],
    )


def prob_apertura(variacion_es: float, coeficientes: dict[str, object] | None = None) -> float:
    """Probabilidad de abrir al alza según cuánto se movieron los futuros (no un valor fijo)."""
    if not np.isfinite(variacion_es):
        raise ValueError("Falta la variación de los futuros")
    c = (coeficientes or cargar_coeficientes())["apertura"]
    # Ningún pronóstico se muestra como seguro: el tope es 99 %.
    return float(np.clip(_logistica(c["a"] + c["b"] * variacion_es * 100), 0.01, 0.99))


# --- Medición -------------------------------------------------------------------------------------


def movimiento_tipico_walk_forward(diario: pd.DataFrame, vix: pd.Series, desde: int) -> pd.Series:
    """Rango diario esperado (HAR + VIX); cada año se estima solo con los años anteriores."""
    lr = np.log(np.log(diario["High"] / diario["Low"]).clip(lower=1e-4))
    x = pd.DataFrame({f"h{n}": lr.rolling(n).mean().shift() for n in (1, 5, 22)})
    x["vix"] = np.log(vix.reindex(diario.index).ffill()).shift()
    completo = x.notna().all(axis=1) & lr.notna()
    salida = pd.Series(np.nan, index=diario.index)
    for anio in range(desde, diario.index.year.max() + 1):
        previos, actual = completo & (x.index.year < anio), completo & (x.index.year == anio)
        if previos.sum() < 500 or not actual.any():
            continue
        beta = np.linalg.lstsq(np.c_[np.ones(previos.sum()), x[previos]], lr[previos], rcond=None)[0]
        salida[actual] = np.exp(np.c_[np.ones(actual.sum()), x[actual]] @ beta)
    return salida


def _ajustar(z: pd.Series, final: pd.Series, actual: pd.Series, sigma: pd.Series) -> dict[str, float]:
    modelo = LogisticRegression(alpha=1e-6).fit(z.to_frame("z"), final > 0)
    resto = (final - actual) / sigma
    return {
        "a": float(modelo.intercept_[0]),
        "b": float(modelo.coef_[0][0]),
        **{f"q{int(q * 100)}": float(resto.quantile(q)) for q in (0.1, 0.5, 0.9)},
    }


def evaluar(actual: pd.Series, final: pd.Series, sigma: pd.Series) -> tuple[dict, dict, pd.DataFrame]:
    """Reentrena cada mes solo con el pasado; devuelve coeficientes finales, métricas y detalle."""
    datos = pd.DataFrame({"actual": actual, "final": final, "sigma": sigma}).dropna()
    datos["z"] = datos["actual"] / datos["sigma"]
    meses = datos.index.to_period("M")
    partes = []
    for mes in meses.unique():
        previo, prueba = datos[meses < mes], datos[meses == mes].copy()
        if len(previo) < MINIMO_ENTRENAMIENTO:
            continue
        c = _ajustar(previo["z"], previo["final"], previo["actual"], previo["sigma"])
        prueba["prob"] = [_logistica(c["a"] + c["b"] * z) for z in prueba["z"]]
        prueba["bajo"] = prueba["actual"] + c["q10"] * prueba["sigma"]
        prueba["alto"] = prueba["actual"] + c["q90"] * prueba["sigma"]
        partes.append(prueba)
    detalle = pd.concat(partes)
    sube = detalle["final"] > 0
    confianza = detalle["prob"].where(detalle["prob"] > 0.5, 1 - detalle["prob"])
    acierta, senal = (detalle["prob"] > 0.5) == sube, confianza >= CONFIANZA_MINIMA
    metricas = {
        "dias": len(detalle),
        "desde": str(detalle.index.min().date()),
        "hasta": str(detalle.index.max().date()),
        "acierto_total": float(acierta.mean()),
        "siempre_sube": float(sube.mean()),
        "dias_con_senal": float(senal.mean()),
        "acierto_con_senal": float(acierta[senal].mean()),
        "ic95_con_senal": [float(v) for v in intervalo_wilson(int(acierta[senal].sum()), int(senal.sum()))],
        "siempre_sube_con_senal": float(sube[senal].mean()),
        "confianza_media_con_senal": float(confianza[senal].mean()),
        "acierto_sin_senal": float(acierta[~senal].mean()),
        "brier": float(((detalle["prob"] - sube) ** 2).mean()),
        "brier_base": float(sube.mean() * (1 - sube.mean())),
        "cobertura_80": float(detalle["final"].between(detalle["bajo"], detalle["alto"]).mean()),
    }
    coeficientes = _ajustar(datos["z"], datos["final"], datos["actual"], datos["sigma"])
    return coeficientes, metricas, detalle


def _descargar() -> dict[str, pd.DataFrame]:
    import yfinance as yf

    def bajar(codigo: str, periodo: str, intervalo: str) -> pd.DataFrame:
        datos = yf.download(
            codigo,
            period=periodo,
            interval=intervalo,
            auto_adjust=False,
            actions=intervalo == "1d",
            progress=False,
            multi_level_index=False,
        )
        if datos.empty:
            raise RuntimeError(f"Yahoo no devolvió datos de {codigo}")
        if intervalo == "1d":
            datos.index = pd.to_datetime(datos.index).tz_localize(None).normalize()
        else:
            datos.index = pd.to_datetime(datos.index, utc=True).tz_convert(ZONA_ET)
        return datos

    return {
        "spy": bajar("SPY", "max", "1d"),
        "voo": bajar("VOO", "max", "1d"),
        "vix": bajar("^VIX", "max", "1d"),
        "voo_1h": bajar("VOO", "730d", "1h"),
        "es_1h": bajar("ES=F", "730d", "1h"),
    }


def _por_dia(datos: pd.DataFrame, columna: str, hora: str) -> pd.Series:
    barras = datos[datos.index.strftime("%H:%M") == hora][columna]
    barras.index = barras.index.tz_localize(None).normalize()
    return barras[~barras.index.duplicated()]


def medir(datos: dict[str, pd.DataFrame]) -> tuple[dict[str, object], dict[str, object]]:
    """Calcula coeficientes y métricas para la apertura y el cierre."""
    spy, voo, vix = datos["spy"], datos["voo"], datos["vix"]["Close"]
    anterior = spy["Close"].shift()
    hueco = (spy["Open"] + spy["Dividends"]) / anterior - 1
    final_spy = (spy["Close"] + spy["Dividends"]) / anterior - 1
    sigma_spy = movimiento_tipico_walk_forward(spy, vix, 2000)
    _, largo, _ = evaluar(hueco, final_spy, sigma_spy)

    sigma = movimiento_tipico_walk_forward(voo, vix, 2014)
    final = (voo["Close"] + voo["Dividends"]) / voo["Close"].shift() - 1
    dia_previo = pd.Series(voo.index, index=voo.index).shift()
    es9 = _por_dia(datos["es_1h"], "Open", "09:00").reindex(voo.index)
    es16 = _por_dia(datos["es_1h"], "Open", "16:00").reindex(dia_previo).to_numpy()
    es = es9 / es16 - 1
    coef_es, real, _ = evaluar(es, final, sigma)
    # Coeficientes y acierto salen de los futuros de las 9:00, lo que producción conoce a esa hora;
    # SPY desde 2000 (con el hueco real) es solo el control de que no es suerte de estos dos años.
    puntos = [{"hora": HORA_PREMARKET, **coef_es, "acierto": real["acierto_con_senal"]}]
    horas = {"premarket_spy_2000": largo, "premarket_es": real}
    resto = (final / sigma).dropna()
    nocturna = {f"q{int(q * 100)}": float(resto.quantile(q)) for q in (0.1, 0.5, 0.9)}
    nocturna["siempre_sube"] = float((final.dropna() > 0).mean())
    for hora in HORAS_SESION:
        barra = f"{int(hora) - 1:02d}:30"
        precio = _por_dia(datos["voo_1h"], "Close", barra).reindex(voo.index)
        actual = (precio + voo["Dividends"]) / voo["Close"].shift() - 1
        coef, metricas, _ = evaluar(actual, final, sigma)
        puntos.append({"hora": hora, **coef, "acierto": metricas["acierto_con_senal"]})
        horas[f"{int(hora)}:30"] = metricas

    apertura_real = (voo["Open"] + voo["Dividends"]) / voo["Close"].shift() - 1
    tabla = pd.DataFrame({"es": es, "real": apertura_real}).dropna()
    meses, filas = tabla.index.to_period("M"), []
    for mes in meses.unique():
        previo, prueba = tabla[meses < mes], tabla[meses == mes].copy()
        if len(previo) >= MINIMO_ENTRENAMIENTO:
            modelo = LogisticRegression(alpha=1e-6).fit(previo[["es"]] * 100, previo["real"] > 0)
            prueba["prob"] = modelo.predict_proba(prueba[["es"]] * 100)[:, 1]
            prueba["fijo"] = ((previo["es"] > 0) == (previo["real"] > 0)).mean()
            filas.append(prueba)
    d = pd.concat(filas)
    sube, confianza = d["real"] > 0, np.maximum(d["prob"], 1 - d["prob"])
    acierta = (d["prob"] > 0.5) == sube
    fijo = d["fijo"].where(d["es"] > 0, 1 - d["fijo"])
    modelo = LogisticRegression(alpha=1e-6).fit(tabla[["es"]] * 100, tabla["real"] > 0)
    senal = confianza >= CONFIANZA_MINIMA
    apertura = {
        "dias": len(d),
        "acierto_total": float(acierta.mean()),
        "dias_con_senal": float(senal.mean()),
        "acierto_con_senal": float(acierta[senal].mean()),
        "brier_calibrado": float(((d["prob"] - sube) ** 2).mean()),
        "brier_probabilidad_fija": float(((fijo - sube) ** 2).mean()),
        "por_confianza": [
            {
                "de": de,
                "a": a,
                "dias": int(tramo.sum()),
                "confianza": float(confianza[tramo].mean()),
                "acierto": float(acierta[tramo].mean()),
            }
            for de, a in ((0.5, 0.6), (0.6, 0.8), (0.8, 0.95), (0.95, 1.01))
            if (tramo := (confianza >= de) & (confianza < a)).any()
        ],
    }
    coeficientes = {
        "version": VERSION,
        "horas": [{k: round(v, 5) for k, v in p.items()} for p in puntos],
        "nocturna": {k: round(v, 5) for k, v in nocturna.items()},
        "apertura": {
            "a": round(float(modelo.intercept_[0]), 5),
            "b": round(float(modelo.coef_[0][0]), 5),
        },
    }
    return coeficientes, {"apertura": apertura, "cierre": horas}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Modelo de cierre de VOO")
    sub = parser.add_subparsers(dest="comando", required=True)
    medir_parser = sub.add_parser("medir")
    medir_parser.add_argument("--salida", type=Path, required=True)
    argumentos = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    coeficientes, metricas = medir(_descargar())
    RUTA_COEFICIENTES.write_text(json.dumps(coeficientes, indent=2) + "\n", encoding="utf-8")
    argumentos.salida.mkdir(parents=True, exist_ok=True)
    (argumentos.salida / "metricas-cierre.json").write_text(
        json.dumps(metricas, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    REGISTRO.info("Coeficientes en %s", RUTA_COEFICIENTES)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
