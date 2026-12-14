from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from apertura.fuentes import mercados
from apertura.fuentes.mercados import (
    descargar_dividendos,
    descargar_es_horario,
    elegir_precio_puntual,
    normalizar_dividendos,
    normalizar_horario,
    normalizar_yfinance,
)


def _diario_multiindice() -> pd.DataFrame:
    columnas = pd.MultiIndex.from_product(
        [["Close", "High", "Low", "Open", "Volume"], ["ES=F"]], names=["Price", "Ticker"]
    )
    indice = pd.DatetimeIndex(["2026-01-02", "2026-01-05"], name="Date")
    return pd.DataFrame(
        [[6000.0, 6010.0, 5980.0, 5990.0, 1000], [None, 6020.0, 5990.0, 6000.0, 2000]],
        index=indice,
        columns=columnas,
    )


def _horario_multiindice() -> pd.DataFrame:
    columnas = pd.MultiIndex.from_product(
        [["Close", "High", "Low", "Open", "Volume"], ["ES=F"]], names=["Price", "Ticker"]
    )
    zona = ZoneInfo("America/New_York")
    indice = pd.DatetimeIndex(
        [datetime(2026, 1, 2, 0, 0, tzinfo=zona), datetime(2026, 1, 2, 1, 0, tzinfo=zona)]
    )
    return pd.DataFrame(
        [[6001.0, 6002.0, 5999.0, 6000.123456, 100], [6003.0, 6004.0, 6001.0, None, 100]],
        index=indice,
        columns=columnas,
    )


def test_normalizar_yfinance_multiindice_descarta_fila_incompleta() -> None:
    resultado = normalizar_yfinance(_diario_multiindice(), "ES=F")

    assert resultado.to_dict("records") == [
        {
            "codigo": "ES=F",
            "fecha": datetime(2026, 1, 2).date(),
            "apertura": 5990.0,
            "maximo": 6010.0,
            "minimo": 5980.0,
            "cierre": 6000.0,
            "volumen": 1000,
        }
    ]


def test_normalizar_yfinance_descarta_barra_de_hoy_antes_del_cierre() -> None:
    zona = ZoneInfo("America/New_York")
    datos = _diario_multiindice().iloc[:1]

    resultado = normalizar_yfinance(
        datos,
        "ES=F",
        ahora=datetime(2026, 1, 2, 11, 40, tzinfo=zona),
    )

    assert resultado.empty


def test_normalizar_yfinance_conserva_barra_de_hoy_despues_del_cierre() -> None:
    zona = ZoneInfo("America/New_York")
    datos = _diario_multiindice().iloc[:1]

    resultado = normalizar_yfinance(
        datos,
        "ES=F",
        ahora=datetime(2026, 1, 2, 16, 30, tzinfo=zona),
    )

    assert len(resultado) == 1


def test_normalizar_yfinance_conserva_hoy_extranjero_solo_con_opcion() -> None:
    zona = ZoneInfo("America/New_York")
    datos = pd.DataFrame(
        {"Open": [100], "High": [101], "Low": [99], "Close": [100], "Volume": [1]},
        index=pd.DatetimeIndex(["2026-01-02"]),
    )

    resultado = normalizar_yfinance(
        datos,
        "^N225",
        ahora=datetime(2026, 1, 2, 11, 40, tzinfo=zona),
        incluir_hoy_extranjeros=True,
    )

    assert len(resultado) == 1


def test_normalizar_yfinance_conserva_barras_de_dias_anteriores() -> None:
    zona = ZoneInfo("America/New_York")
    datos = _diario_multiindice().iloc[:1]

    resultado = normalizar_yfinance(
        datos,
        "ES=F",
        ahora=datetime(2026, 1, 5, 11, 40, tzinfo=zona),
    )

    assert len(resultado) == 1


def test_normalizar_yfinance_redondea_precios_y_convierte_volumen_a_entero() -> None:
    datos = pd.DataFrame(
        {
            "Open": [650.359985351562],
            "High": [651.987654321],
            "Low": [649.123456789],
            "Close": [650.555555555],
            "Volume": [1234.0],
        },
        index=pd.DatetimeIndex(["2026-01-02"]),
    )

    resultado = normalizar_yfinance(datos, "VOO", ahora=datetime(2026, 1, 3, 12, 0))

    assert resultado.to_dict("records") == [
        {
            "codigo": "VOO",
            "fecha": datetime(2026, 1, 2).date(),
            "apertura": 650.36,
            "maximo": 651.9877,
            "minimo": 649.1235,
            "cierre": 650.5556,
            "volumen": 1234,
        }
    ]


def test_elegir_precio_puntual_prefiere_barra_exacta() -> None:
    zona = ZoneInfo("America/New_York")
    indice = pd.DatetimeIndex(
        [
            datetime(2026, 1, 2, 9, 29, tzinfo=zona),
            datetime(2026, 1, 2, 9, 30, tzinfo=zona),
        ]
    )
    datos = pd.DataFrame({"Open": [5999.0, 6000.0]}, index=indice)

    assert elegir_precio_puntual(datos, datetime(2026, 1, 2, 9, 30, tzinfo=zona)) == 6000.0


def test_elegir_precio_puntual_redondea_a_cuatro_decimales() -> None:
    zona = ZoneInfo("America/New_York")
    datos = pd.DataFrame(
        {"Open": [650.359985351562]},
        index=pd.DatetimeIndex([datetime(2026, 1, 2, 9, 30, tzinfo=zona)]),
    )

    assert elegir_precio_puntual(datos, datetime(2026, 1, 2, 9, 30, tzinfo=zona)) == 650.36


def test_elegir_precio_puntual_usa_anterior_cercana() -> None:
    zona = ZoneInfo("America/New_York")
    datos = pd.DataFrame(
        {"Open": [5999.0]},
        index=pd.DatetimeIndex([datetime(2026, 1, 2, 9, 27, tzinfo=zona)]),
    )

    assert elegir_precio_puntual(datos, datetime(2026, 1, 2, 9, 30, tzinfo=zona)) == 5999.0


def test_elegir_precio_puntual_devuelve_none_sin_barra_cercana() -> None:
    zona = ZoneInfo("America/New_York")
    datos = pd.DataFrame(
        {"Open": [5999.0]},
        index=pd.DatetimeIndex([datetime(2026, 1, 2, 9, 24, tzinfo=zona)]),
    )

    assert elegir_precio_puntual(datos, datetime(2026, 1, 2, 9, 30, tzinfo=zona)) is None


def test_normalizar_dividendos_usa_fecha_et_y_redondea_monto() -> None:
    zona = ZoneInfo("America/New_York")
    dividendos = pd.Series(
        [1.82345678, 0.0],
        index=pd.DatetimeIndex(
            [datetime(2026, 9, 28, 9, 30, tzinfo=zona), datetime(2026, 12, 28, 9, 30, tzinfo=zona)]
        ),
    )

    resultado = normalizar_dividendos(dividendos, "VOO")

    assert resultado.to_dict("records") == [
        {"codigo": "VOO", "fecha": datetime(2026, 9, 28).date(), "monto": 1.823457}
    ]


def test_normalizar_horario_extrae_open_multiindice_y_conserva_zona() -> None:
    resultado = normalizar_horario(_horario_multiindice())

    assert resultado["codigo"].tolist() == ["ES=F"]
    assert resultado["precio"].tolist() == [6000.1235]
    assert resultado.loc[0, "capturado_en"].tzinfo == ZoneInfo("America/New_York")
    assert resultado.loc[0, "capturado_en"].hour == 0


def test_descargar_diario_usa_yfinance_sin_hilos(monkeypatch) -> None:
    llamadas: list[dict] = []

    def descargar_falsa(*args, **kwargs):
        llamadas.append(kwargs)
        return _diario_multiindice().iloc[:1]

    monkeypatch.setattr(mercados.yf, "download", descargar_falsa)

    resultado = mercados.descargar_diario(["ES=F"], datetime(2026, 1, 1).date())

    assert len(resultado) == 1
    assert llamadas[0]["auto_adjust"] is False
    assert llamadas[0]["progress"] is False
    assert llamadas[0]["threads"] is False


def test_descargar_dividendos_usa_ticker_y_normaliza(monkeypatch) -> None:
    zona = ZoneInfo("America/New_York")
    dividendos = pd.Series([1.82345678], index=pd.DatetimeIndex([datetime(2026, 9, 28, 9, 30, tzinfo=zona)]))
    codigos: list[str] = []

    class TickerFalso:
        def __init__(self, codigo: str) -> None:
            codigos.append(codigo)

        @property
        def dividends(self) -> pd.Series:
            return dividendos

    monkeypatch.setattr(mercados.yf, "Ticker", TickerFalso)

    resultado = descargar_dividendos(["VOO"])

    assert codigos == ["VOO"]
    assert resultado["monto"].tolist() == [1.823457]


def test_descargar_es_horario_usa_parametros_de_yfinance(monkeypatch) -> None:
    llamadas: list[dict] = []

    def descargar_falsa(*args, **kwargs):
        llamadas.append(kwargs)
        return _horario_multiindice()

    monkeypatch.setattr(mercados.yf, "download", descargar_falsa)

    resultado = descargar_es_horario(729)

    assert len(resultado) == 1
    assert llamadas[0] == {
        "period": "729d",
        "interval": "1h",
        "auto_adjust": False,
        "progress": False,
        "threads": False,
    }
