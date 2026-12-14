from datetime import date

from apertura.ingesta import calcular_desde_incremental, crear_parser


def test_calcular_fecha_incremental_sin_historial() -> None:
    assert calcular_desde_incremental(None) == date(2010, 1, 1)


def test_calcular_fecha_incremental_con_solapamiento() -> None:
    assert calcular_desde_incremental(date(2026, 1, 10)) == date(2026, 1, 5)


def test_calcular_fecha_incremental_respeta_desde_explicito() -> None:
    assert calcular_desde_incremental(date(2026, 1, 10), date(2020, 1, 1)) == date(2020, 1, 1)


def test_es_horario_usa_diez_dias_por_defecto() -> None:
    argumentos = crear_parser().parse_args(["es-horario"])

    assert argumentos.dias == 10
