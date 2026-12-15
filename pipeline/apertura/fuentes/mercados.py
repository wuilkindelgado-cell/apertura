"""Descarga y preparación de precios de Yahoo Finance."""

from __future__ import annotations

import logging
import time
from datetime import date, datetime, timedelta
from datetime import time as hora
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf

REGISTRO = logging.getLogger(__name__)
COLUMNAS_SALIDA = ["codigo", "fecha", "apertura", "maximo", "minimo", "cierre", "volumen"]
COLUMNAS_DIVIDENDOS = ["codigo", "fecha", "monto"]
COLUMNAS_HORARIAS = ["codigo", "capturado_en", "precio"]
ZONA_NUEVA_YORK = ZoneInfo("America/New_York")
CODIGOS_EXTRANJEROS = {"^N225", "^HSI", "^STOXX50E", "^GDAXI"}


def _columnas_de_ticker(df_crudo: pd.DataFrame, codigo: str) -> pd.DataFrame:
    """Extrae las columnas de un ticker de la respuesta MultiIndex de yfinance."""
    if not isinstance(df_crudo.columns, pd.MultiIndex):
        return df_crudo.copy()
    for nivel in range(df_crudo.columns.nlevels):
        if codigo in df_crudo.columns.get_level_values(nivel):
            return df_crudo.xs(codigo, axis=1, level=nivel, drop_level=True).copy()
    raise ValueError(f"La respuesta de yfinance no contiene el ticker {codigo}")


def normalizar_yfinance(
    df_crudo: pd.DataFrame,
    codigo: str,
    ahora: datetime | None = None,
    incluir_hoy_extranjeros: bool = False,
) -> pd.DataFrame:
    """Convierte una respuesta diaria de yfinance en precios largos y validados."""
    if df_crudo.empty:
        return pd.DataFrame(columns=COLUMNAS_SALIDA)
    datos = _columnas_de_ticker(df_crudo, codigo).copy()
    datos.columns = [str(columna) for columna in datos.columns]
    datos = datos.rename(
        columns={
            "Open": "apertura",
            "High": "maximo",
            "Low": "minimo",
            "Close": "cierre",
            "Volume": "volumen",
        }
    )
    requeridas = ["apertura", "maximo", "minimo", "cierre"]
    faltantes = set(requeridas) - set(datos.columns)
    if faltantes:
        raise ValueError(f"Faltan columnas de precios para {codigo}: {', '.join(sorted(faltantes))}")
    datos[requeridas] = datos[requeridas].apply(pd.to_numeric, errors="coerce")
    datos[requeridas] = datos[requeridas].round(4)
    if "volumen" in datos:
        datos["volumen"] = pd.to_numeric(datos["volumen"], errors="coerce").round().astype("Int64")
    else:
        datos["volumen"] = None
    validas = datos[requeridas].notna().all(axis=1) & (datos[requeridas] > 0).all(axis=1)
    descartadas = int((~validas).sum())
    if descartadas:
        REGISTRO.warning(
            "Se descartaron %s filas incompletas o con precios no positivos de %s",
            descartadas,
            codigo,
        )
    datos = datos.loc[validas, ["apertura", "maximo", "minimo", "cierre", "volumen"]].copy()
    fechas = pd.to_datetime(datos.index)
    if getattr(fechas, "tz", None) is not None:
        fechas = fechas.tz_localize(None)
    datos.insert(0, "fecha", fechas.date)
    datos.insert(0, "codigo", codigo)
    zona = ZoneInfo("America/New_York")
    ahora_et = ahora or datetime.now(zona)
    if ahora_et.tzinfo is None:
        ahora_et = ahora_et.replace(tzinfo=zona)
    else:
        ahora_et = ahora_et.astimezone(zona)
    if ahora_et.time() < hora(16, 15) and not (incluir_hoy_extranjeros and codigo in CODIGOS_EXTRANJEROS):
        datos = datos.loc[datos["fecha"] != ahora_et.date()].copy()
    return datos.reset_index(drop=True)[COLUMNAS_SALIDA]


def descargar_diario(
    codigos: list[str],
    desde: date,
    hasta: date | None = None,
    ahora: datetime | None = None,
    incluir_hoy_extranjeros: bool = False,
) -> pd.DataFrame:
    """Descarga en serie para evitar bloqueos de la caché sqlite de yfinance."""
    hasta_real = hasta or date.today()
    resultados: list[pd.DataFrame] = []
    for codigo in codigos:
        ultimo_error: Exception | None = None
        for intento in range(3):
            try:
                crudo = yf.download(
                    codigo,
                    start=desde.isoformat(),
                    end=(hasta_real + timedelta(days=1)).isoformat(),
                    interval="1d",
                    auto_adjust=False,
                    progress=False,
                    threads=False,
                )
                if crudo.empty:
                    raise RuntimeError("yfinance no devolvió barras")
                resultados.append(
                    normalizar_yfinance(
                        crudo,
                        codigo,
                        ahora=ahora,
                        incluir_hoy_extranjeros=incluir_hoy_extranjeros,
                    )
                )
                break
            except Exception as error:
                ultimo_error = error
                if intento < 2:
                    espera = 2 * (2**intento)
                    REGISTRO.warning("Falló %s; reintento en %s s: %s", codigo, espera, error)
                    time.sleep(espera)
        else:
            raise RuntimeError(f"No se pudo descargar {codigo} tras 3 intentos") from ultimo_error
    if not resultados:
        return pd.DataFrame(columns=COLUMNAS_SALIDA)
    return pd.concat(resultados, ignore_index=True)


def _indice_en_nueva_york(indice: pd.Index) -> pd.DatetimeIndex:
    """Devuelve un índice horario localizado en la zona de la bolsa de Nueva York."""
    fechas = pd.DatetimeIndex(pd.to_datetime(indice))
    if fechas.tz is None:
        return fechas.tz_localize(ZONA_NUEVA_YORK)
    return fechas.tz_convert(ZONA_NUEVA_YORK)


def normalizar_dividendos(dividendos: pd.Series, codigo: str) -> pd.DataFrame:
    """Convierte los dividendos de yfinance a fechas ex-dividendo de Nueva York."""
    if dividendos.empty:
        return pd.DataFrame(columns=COLUMNAS_DIVIDENDOS)
    datos = pd.DataFrame({"monto": pd.to_numeric(dividendos, errors="coerce")})
    datos["fecha"] = _indice_en_nueva_york(datos.index).date
    datos["monto"] = datos["monto"].round(6)
    validas = datos["monto"].notna() & (datos["monto"] > 0)
    descartadas = int((~validas).sum())
    if descartadas:
        REGISTRO.warning("Se descartaron %s dividendos inválidos de %s", descartadas, codigo)
    datos = datos.loc[validas, ["fecha", "monto"]].copy()
    datos.insert(0, "codigo", codigo)
    return datos.sort_values("fecha", ignore_index=True)[COLUMNAS_DIVIDENDOS]


def descargar_dividendos(codigos: list[str]) -> pd.DataFrame:
    """Descarga dividendos por ticker con los reintentos usados en precios diarios."""
    resultados: list[pd.DataFrame] = []
    for codigo in codigos:
        ultimo_error: Exception | None = None
        for intento in range(3):
            try:
                crudo = yf.Ticker(codigo).dividends
                if crudo.empty:
                    raise RuntimeError("yfinance no devolvió dividendos")
                resultados.append(normalizar_dividendos(crudo, codigo))
                break
            except Exception as error:
                ultimo_error = error
                if intento < 2:
                    espera = 2 * (2**intento)
                    REGISTRO.warning("Falló %s; reintento en %s s: %s", codigo, espera, error)
                    time.sleep(espera)
        else:
            raise RuntimeError(
                f"No se pudo descargar dividendos de {codigo} tras 3 intentos"
            ) from ultimo_error
    if not resultados:
        return pd.DataFrame(columns=COLUMNAS_DIVIDENDOS)
    return pd.concat(resultados, ignore_index=True)


def normalizar_horario(df_crudo: pd.DataFrame, codigo: str = "ES=F") -> pd.DataFrame:
    """Convierte el Open horario de yfinance en capturas de precio puntuales."""
    if df_crudo.empty:
        return pd.DataFrame(columns=COLUMNAS_HORARIAS)
    aperturas = pd.to_numeric(_serie_open(df_crudo), errors="coerce")
    datos = pd.DataFrame({"precio": aperturas.round(4)})
    datos["capturado_en"] = _indice_en_nueva_york(datos.index)
    validas = datos["precio"].notna() & (datos["precio"] > 0)
    descartadas = int((~validas).sum())
    if descartadas:
        REGISTRO.warning("Se descartaron %s barras horarias inválidas de %s", descartadas, codigo)
    datos = datos.loc[validas, ["capturado_en", "precio"]].copy()
    datos.insert(0, "codigo", codigo)
    return datos.sort_values("capturado_en", ignore_index=True)[COLUMNAS_HORARIAS]


def descargar_es_horario(dias: int = 729) -> pd.DataFrame:
    """Descarga las barras horarias recientes del futuro continuo E-mini S&P 500."""
    if dias < 1:
        raise ValueError("dias debe ser un entero positivo")
    ultimo_error: Exception | None = None
    for intento in range(3):
        try:
            crudo = yf.download(
                "ES=F",
                period=f"{dias}d",
                interval="1h",
                auto_adjust=False,
                progress=False,
                threads=False,
            )
            if crudo.empty:
                raise RuntimeError("yfinance no devolvió barras horarias de ES=F")
            return normalizar_horario(crudo)
        except Exception as error:
            ultimo_error = error
            if intento < 2:
                espera = 2 * (2**intento)
                REGISTRO.warning("Falló ES=F horario; reintento en %s s: %s", espera, error)
                time.sleep(espera)
    raise RuntimeError("No se pudo descargar ES=F horario tras 3 intentos") from ultimo_error


def _serie_open(df_1m: pd.DataFrame) -> pd.Series:
    """Extrae Open de una respuesta minuto a minuto, plana o multinivel."""
    datos = df_1m.copy()
    if isinstance(datos.columns, pd.MultiIndex):
        for nivel in range(datos.columns.nlevels):
            if "Open" in datos.columns.get_level_values(nivel):
                datos = datos.xs("Open", axis=1, level=nivel, drop_level=True)
                break
        if isinstance(datos, pd.DataFrame):
            if datos.shape[1] != 1:
                raise ValueError("La respuesta minuto a minuto tiene más de una columna Open")
            return datos.iloc[:, 0]
    if "Open" not in datos:
        raise ValueError("La respuesta minuto a minuto no tiene columna Open")
    return datos["Open"]


def elegir_precio_puntual(df_1m: pd.DataFrame, momento: datetime) -> float | None:
    """Elige Open exacto o el anterior más cercano, con tolerancia de cinco minutos."""
    if df_1m.empty:
        return None
    aperturas = _serie_open(df_1m).dropna()
    if aperturas.empty:
        return None
    indice = pd.to_datetime(aperturas.index)
    zona = ZoneInfo("America/New_York")
    objetivo = pd.Timestamp(momento)
    if objetivo.tzinfo is None:
        objetivo = objetivo.tz_localize(zona)
    else:
        objetivo = objetivo.tz_convert(zona)
    if getattr(indice, "tz", None) is None:
        indice = indice.tz_localize(zona)
    else:
        indice = indice.tz_convert(zona)
    serie = pd.Series(aperturas.to_numpy(), index=indice).sort_index()
    candidatas = serie.loc[serie.index <= objetivo]
    if candidatas.empty:
        return None
    instante = candidatas.index[-1]
    if objetivo - instante > pd.Timedelta(minutes=5):
        return None
    precio = float(candidatas.iloc[-1])
    return round(precio, 4) if precio > 0 else None


def ultimo_cierre_valido(df_1m: pd.DataFrame, codigo: str = "VOO") -> float | None:
    """Devuelve el último Close positivo de una descarga de minutos de Yahoo."""
    if df_1m.empty:
        return None
    datos = _columnas_de_ticker(df_1m, codigo)
    if "Close" not in datos:
        raise ValueError("La respuesta minuto a minuto no tiene columna Close")
    cierres = pd.to_numeric(datos["Close"], errors="coerce").dropna()
    cierres = cierres[cierres > 0]
    if cierres.empty:
        return None
    return round(float(cierres.iloc[-1]), 4)


def capturar_puntual(codigo: str, fecha: date, hora_et: str) -> float | None:
    """Obtiene el Open de un futuro a la hora ET solicitada."""
    objetivo_hora = hora.fromisoformat(hora_et)
    zona = ZoneInfo("America/New_York")
    momento = datetime.combine(fecha, objetivo_hora, tzinfo=zona)
    crudo = yf.download(
        codigo,
        start=fecha.isoformat(),
        end=(fecha + timedelta(days=1)).isoformat(),
        interval="1m",
        auto_adjust=False,
        progress=False,
        threads=False,
    )
    precio = elegir_precio_puntual(crudo, momento)
    if precio is None:
        REGISTRO.warning("No hay barra de %s a menos de cinco minutos de %s", codigo, momento.isoformat())
    return precio
