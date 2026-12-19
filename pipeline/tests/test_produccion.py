"""Pruebas del calendario y de las reglas de producción diarias."""

from __future__ import annotations

import json
import os
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from apertura import produccion
from apertura.calendario_bursatil import (
    dia_de_mercado_anterior,
    es_dia_de_mercado,
    siguiente_dia_de_mercado,
    ventana,
)
from apertura.db import insertar_precios_puntuales, mapa_series, upsert_dividendos, upsert_precios_diarios
from apertura.features.dataset import HORA_ES_PREMARKET, DatosHistoricos
from apertura.modelo.backtest import ParametrosModelo
from apertura.produccion import (
    _selecciones,
    predecir_todas,
    recalcular_resultados,
    regla_nocturna,
    regla_premarket,
    resultado,
    verificar_datos_frescos,
)

NUEVA_YORK = ZoneInfo("America/New_York")


def test_calendario_bursatil_y_ventanas_con_horario_de_verano() -> None:
    assert not es_dia_de_mercado(date(2026, 12, 25))
    assert not es_dia_de_mercado(date(2026, 12, 26))
    assert siguiente_dia_de_mercado(date(2026, 12, 25)) == date(2026, 12, 28)
    assert dia_de_mercado_anterior(date(2026, 12, 28)) == date(2026, 12, 24)
    # El cierre temprano no cambia la ventana nocturna de las 16:15 ET.
    assert ventana("noche", datetime(2026, 11, 27, 21, 15, tzinfo=UTC))
    assert ventana("manana", datetime(2026, 1, 5, 13, 45, tzinfo=UTC))
    assert not ventana("manana", datetime(2026, 1, 5, 12, 45, tzinfo=UTC))
    assert ventana("manana", datetime(2026, 7, 6, 12, 45, tzinfo=UTC))
    assert not ventana("manana", datetime(2026, 7, 6, 13, 45, tzinfo=UTC))
    assert ventana("noche", datetime(2026, 1, 5, 21, 35, tzinfo=UTC))
    assert not ventana("noche", datetime(2026, 1, 5, 20, 35, tzinfo=UTC))
    assert ventana("noche", datetime(2026, 7, 6, 20, 35, tzinfo=UTC))
    assert ventana("noche", datetime(2026, 7, 6, 21, 35, tzinfo=UTC))


def test_reglas_productivas_y_unidades() -> None:
    assert regla_premarket(0.0042) == ("alza", pytest.approx(0.99), "alta")
    assert regla_premarket(-0.0042)[0] == "baja"
    # Un movimiento casi nulo no es una señal, aunque tenga signo.
    assert regla_premarket(0.0)[0] == "neutral"
    assert regla_premarket(-0.0001)[0] == "neutral"
    assert regla_nocturna(0.57) == ("neutral", 0.57, "baja")
    with pytest.raises(RuntimeError, match="Faltan datos de ES"):
        regla_premarket(float("nan"))


@pytest.mark.integracion
def test_selecciones_prefiere_la_ultima_fila_y_recurre_al_json(conexion_integracion) -> None:
    respaldo = _selecciones(conexion_integracion)
    with conexion_integracion.cursor() as cursor:
        for clave, seleccion in respaldo.items():
            cursor.execute(
                "insert into seleccion_produccion (clave, datos) values (%s, %s::jsonb)",
                (clave, json.dumps(seleccion)),
            )
        cursor.execute(
            """insert into seleccion_produccion (clave, datos, calculada_en)
               values ('voo:premarket', '{"acierto_linea_base": 0.91}'::jsonb, now() + interval '1 second')"""
        )
    conexion_integracion.commit()

    assert _selecciones(conexion_integracion)["voo:premarket"]["acierto_linea_base"] == 0.91

    with conexion_integracion.cursor() as cursor:
        cursor.execute("delete from seleccion_produccion where clave = 'es_proxy:nocturna'")
    conexion_integracion.commit()
    assert _selecciones(conexion_integracion) == respaldo


def test_resultado_suma_dividendo_y_guarda_porcentaje(conexion_integracion) -> None:
    ids = mapa_series(conexion_integracion)
    fecha = date(2026, 6, 2)
    anterior = date(2026, 6, 1)
    precios = pd.DataFrame(
        [
            {
                "serie_id": ids["VOO"],
                "fecha": anterior,
                "apertura": 99,
                "maximo": 101,
                "minimo": 98,
                "cierre": 100,
                "volumen": 1,
            },
            {
                "serie_id": ids["VOO"],
                "fecha": fecha,
                "apertura": 99,
                "maximo": 101,
                "minimo": 98,
                "cierre": 100,
                "volumen": 1,
            },
        ]
    )
    upsert_precios_diarios(conexion_integracion, precios)
    upsert_dividendos(
        conexion_integracion, pd.DataFrame([{"serie_id": ids["VOO"], "fecha": fecha, "monto": 2}])
    )

    resultado(conexion_integracion, fecha, "VOO")

    with conexion_integracion.cursor() as cursor:
        cursor.execute("select variacion_pct, direccion_real, dentro_rango from resultado")
        variacion, direccion, dentro = cursor.fetchone()
    assert variacion == pytest.approx(1.0)
    assert direccion == "alza"
    assert dentro is None


@pytest.mark.integracion
def test_produccion_integrada_es_idempotente_y_registra_error(conexion_integracion, monkeypatch) -> None:
    ids = mapa_series(conexion_integracion)
    fechas = pd.bdate_range("2024-01-02", periods=550)
    filas: list[dict[str, object]] = []
    for posicion, fecha_ts in enumerate(fechas):
        for codigo, base in (("VOO", 500.0), ("SPY", 600.0)):
            cierre = base + posicion * 0.2
            filas.append(
                {
                    "serie_id": ids[codigo],
                    "fecha": fecha_ts.date(),
                    "apertura": cierre * (1 + (0.002 if posicion % 2 else -0.001)),
                    "maximo": cierre * 1.01,
                    "minimo": cierre * 0.99,
                    "cierre": cierre,
                    "volumen": 1_000,
                }
            )
        cierre_vix = 18 + (posicion % 10) * 0.1
        filas.append(
            {
                "serie_id": ids["^VIX"],
                "fecha": fecha_ts.date(),
                "apertura": cierre_vix,
                "maximo": cierre_vix * 1.02,
                "minimo": cierre_vix * 0.98,
                "cierre": cierre_vix,
                "volumen": 1_000,
            }
        )
    upsert_precios_diarios(conexion_integracion, pd.DataFrame(filas))
    horas = []
    for posicion, fecha_ts in enumerate(fechas):
        dia = fecha_ts.date()
        horas.extend(
            [
                {
                    "serie_id": ids["ES=F"],
                    "capturado_en": datetime.combine(dia, datetime.min.time(), NUEVA_YORK).replace(
                        hour=HORA_ES_PREMARKET
                    ),
                    "precio": 5_000 + posicion,
                },
                {
                    "serie_id": ids["ES=F"],
                    "capturado_en": datetime.combine(dia, datetime.min.time(), NUEVA_YORK).replace(hour=16),
                    "precio": 4_990 + posicion,
                },
            ]
        )
    insertar_precios_puntuales(conexion_integracion, pd.DataFrame(horas))
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    fecha = fechas[-1].date()
    parametros = ParametrosModelo(n_estimators=8, min_child_samples=5)

    assert predecir_todas(conexion_integracion, "premarket", fecha, parametros=parametros) == 2
    assert predecir_todas(conexion_integracion, "nocturna", fecha, parametros=parametros) == 2
    assert predecir_todas(conexion_integracion, "premarket", fecha, parametros=parametros) == 0
    recalcular_resultados(conexion_integracion, fecha)
    with conexion_integracion.cursor() as cursor:
        cursor.execute("select count(*) from modelo")
        assert cursor.fetchone()[0] == 4
        cursor.execute(
            """select count(*), bool_and(rango_bajo_pct <= variacion_esperada_pct
               and variacion_esperada_pct <= rango_alto_pct) from prediccion"""
        )
        assert cursor.fetchone() == (4, True)
        cursor.execute("select max(abs(variacion_esperada_pct)) from prediccion")
        assert float(cursor.fetchone()[0]) < 100
        cursor.execute(
            """select count(*), bool_and(precio_compra < precio_referencia
               and precio_referencia < precio_alto) from prediccion_rango"""
        )
        assert cursor.fetchone() == (2, True)
        cursor.execute(
            "select estado from ejecucion_pipeline where tarea = 'prediccion-premarket' order by id"
        )
        assert [fila[0] for fila in cursor.fetchall()] == ["ok", "ok"]
    with pytest.raises(RuntimeError, match="Falta el precio"):
        recalcular_resultados(conexion_integracion, date(2026, 12, 31))
    with conexion_integracion.cursor() as cursor:
        cursor.execute(
            "select estado from ejecucion_pipeline where tarea = 'resultado' order by id desc limit 1"
        )
        assert cursor.fetchone()[0] == "error"


def _datos_minimos(es_capturas: list[str], fechas_voo: list[str]) -> DatosHistoricos:
    return DatosHistoricos(
        precios={"VOO": pd.DataFrame({"fecha": pd.to_datetime(fechas_voo)})},
        observaciones={},
        subastas=pd.DataFrame(),
        es_horario=pd.DataFrame({"capturado_en": pd.to_datetime(es_capturas, utc=True), "precio": 1.0}),
        dividendos={},
    )


def test_premarket_falla_si_falta_la_barra_de_es_de_hoy() -> None:
    # Solo hay barras del lunes 14: el martes 15 no debe reutilizar la variación del lunes.
    datos = _datos_minimos(["2026-12-14T13:00:00Z", "2026-12-14T21:00:00Z"], ["2026-12-14"])
    with pytest.raises(RuntimeError, match="09:00 ET"):
        verificar_datos_frescos(datos, "premarket", date(2026, 12, 15))
    # 13:00 UTC del 15 = 08:00 ET: no basta, el premarket usa la barra de las 09:00 (ADR-027).
    solo_ocho = _datos_minimos(["2026-12-15T13:00:00Z"], ["2026-12-14"])
    with pytest.raises(RuntimeError, match="09:00 ET"):
        verificar_datos_frescos(solo_ocho, "premarket", date(2026, 12, 15))
    # 14:00 UTC del 15 = 09:00 ET: ahora sí está.
    con_hoy = _datos_minimos(["2026-12-15T14:00:00Z"], ["2026-12-14"])
    verificar_datos_frescos(con_hoy, "premarket", date(2026, 12, 15))


def test_nocturna_falla_si_falta_el_cierre_del_ultimo_dia_de_mercado() -> None:
    # Predicción para el lunes 2026-12-28: el último día de mercado es el jueves 24 (25 es feriado).
    datos = _datos_minimos([], ["2026-12-23"])
    with pytest.raises(RuntimeError, match="2026-12-24"):
        verificar_datos_frescos(datos, "nocturna", date(2026, 12, 28))
    verificar_datos_frescos(_datos_minimos([], ["2026-12-24"]), "nocturna", date(2026, 12, 28))


def test_ponerse_al_dia_repasa_en_orden_y_solo_exige_el_dia_de_hoy(monkeypatch) -> None:
    class ConexionFalsa:
        deshechos = 0

        def rollback(self) -> None:
            self.deshechos += 1

    conexion = ConexionFalsa()
    repasadas: list[date] = []

    def recalcular(_conn, fecha: date) -> int:
        repasadas.append(fecha)
        if fecha in fallan:
            raise RuntimeError("sin precio")
        return 2

    monkeypatch.setattr(produccion, "recalcular_resultados", recalcular)
    monkeypatch.setattr(produccion, "ejecutar_simulacion", lambda _conn, _fecha: 0)
    viernes = date(2026, 12, 18)
    fallan = {date(2026, 12, 15)}
    assert produccion.ponerse_al_dia(conexion, viernes) == 8
    assert repasadas == [date(2026, 12, dia) for dia in (14, 15, 16, 17, 18)]
    assert conexion.deshechos == 1
    fallan = {viernes}
    with pytest.raises(RuntimeError, match="sin precio"):
        produccion.ponerse_al_dia(conexion, viernes)
