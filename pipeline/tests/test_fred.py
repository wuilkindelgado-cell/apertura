from datetime import date

from apertura.fuentes import fred
from apertura.fuentes.fred import parsear_csv_fred


def test_parsear_csv_fred_descarta_punto_y_vacios() -> None:
    texto = "observation_date,DGS10\n2026-01-01,4.50\n2026-01-02,.\n2026-01-03,\n"

    resultado = parsear_csv_fred(texto, "DGS10")

    assert resultado.to_dict("records") == [{"codigo": "DGS10", "fecha": date(2026, 1, 1), "valor": 4.5}]


def test_parsear_csv_fred_redondea_valores_a_seis_decimales() -> None:
    texto = "observation_date,DGS10\n2026-01-01,4.123456789\n"

    resultado = parsear_csv_fred(texto, "DGS10")

    assert resultado.to_dict("records") == [{"codigo": "DGS10", "fecha": date(2026, 1, 1), "valor": 4.123457}]


def test_descargar_serie_usa_endpoint_y_timeout(monkeypatch) -> None:
    class Respuesta:
        text = "observation_date,DGS10\n2026-01-01,4.5\n"

        def raise_for_status(self) -> None:
            return None

    llamadas: list[dict] = []

    def obtener_falso(*args, **kwargs):
        llamadas.append(kwargs)
        return Respuesta()

    monkeypatch.setattr(fred.httpx, "get", obtener_falso)

    resultado = fred.descargar_serie("DGS10", date(2026, 1, 1))

    assert len(resultado) == 1
    assert llamadas == [{"params": {"id": "DGS10", "cosd": "2026-01-01"}, "timeout": 30.0}]
