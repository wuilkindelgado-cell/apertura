"""Predicción del cierre, probabilidad de apertura calibrada y cambio de contrato de ES."""

from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from apertura.cierre import actualizar_en_sesion, guardar_cierre
from apertura.db import mapa_series, upsert_precios_diarios
from apertura.features.dataset import DatosHistoricos
from apertura.modelo.cierre import evaluar, predecir_cierre, predecir_cierre_nocturno, prob_apertura
from apertura.vencimiento import cerca_del_vencimiento, corregir_salto_de_contrato

NUEVA_YORK = ZoneInfo("America/New_York")


def test_la_confianza_de_la_apertura_depende_del_tamano_del_movimiento() -> None:
    assert prob_apertura(0.0002) < 0.65
    assert 0.6 < prob_apertura(0.001) < prob_apertura(0.003) <= 0.99
    assert prob_apertura(-0.01) == pytest.approx(0.01)


def test_el_cierre_da_senal_solo_con_un_movimiento_relevante() -> None:
    assert predecir_cierre(0.0005, 0.01, 9).direccion == "neutral"
    assert predecir_cierre(0.008, 0.01, 9).direccion == "alza"
    assert predecir_cierre(-0.008, 0.01, 9).direccion == "baja"
    nocturna = predecir_cierre_nocturno(0.01)
    assert nocturna.direccion == "neutral"
    assert nocturna.bajo_pct < 0 < nocturna.alto_pct


def test_el_mismo_movimiento_es_mas_seguro_y_el_rango_mas_estrecho_al_final_del_dia() -> None:
    horas = [predecir_cierre(0.004, 0.01, hora) for hora in (9, 10.5, 11, 13.2, 15.5, 15.9)]
    probabilidades = [p.prob_alza for p in horas]
    anchos = [p.alto_pct - p.bajo_pct for p in horas]
    assert probabilidades == sorted(probabilidades)
    assert anchos == sorted(anchos, reverse=True)
    assert all(p.bajo_pct <= p.variacion_pct <= p.alto_pct for p in horas)


@pytest.mark.parametrize("variacion,sigma", [(float("nan"), 0.01), (0.01, 0.0), (0.01, float("nan"))])
def test_el_cierre_rechaza_datos_incompletos(variacion: float, sigma: float) -> None:
    with pytest.raises(ValueError):
        predecir_cierre(variacion, sigma, 9)


def test_la_evaluacion_no_mira_el_futuro() -> None:
    fechas = pd.bdate_range("2022-01-03", periods=420)
    azar = np.random.default_rng(7)
    actual = pd.Series(azar.normal(0, 0.005, 420), index=fechas)
    final = actual + azar.normal(0, 0.005, 420)
    sigma = pd.Series(0.01, index=fechas)
    _, _, original = evaluar(actual, final, sigma)
    corte = original.index[40].to_period("M")
    alterado = final.where(final.index.to_period("M") < corte, -final * 30)
    _, _, cambiado = evaluar(actual, alterado, sigma)
    antes = original.index.to_period("M") <= corte
    pd.testing.assert_series_equal(original.loc[antes, "prob"], cambiado.loc[antes, "prob"])


def _datos_es(p16: float, p9: float, fecha: date) -> DatosHistoricos:
    return DatosHistoricos(
        precios={"VOO": pd.DataFrame({"fecha": pd.to_datetime(["2026-12-11"]), "cierre": [600.0]})},
        es_horario=pd.DataFrame(
            {
                "capturado_en": [
                    datetime(2026, 12, 11, 16, tzinfo=NUEVA_YORK).astimezone(UTC),
                    datetime(fecha.year, fecha.month, fecha.day, 9, tzinfo=NUEVA_YORK).astimezone(UTC),
                ],
                "precio": [p16, p9],
            }
        ),
    )


def test_el_cambio_de_contrato_no_inventa_un_movimiento() -> None:
    assert cerca_del_vencimiento(date(2026, 12, 14))
    assert not cerca_del_vencimiento(date(2026, 12, 4))
    assert not cerca_del_vencimiento(date(2026, 11, 20))
    lunes = date(2026, 12, 14)
    datos = _datos_es(7000, 7085, lunes)  # +1,21 % falso; VOO marca +0,20 %.
    corregido = corregir_salto_de_contrato(datos, lunes, lambda _: 601.2)
    assert corregido.es_horario["precio"].iloc[-1] == pytest.approx(7014)
    assert datos.es_horario["precio"].iloc[-1] == 7085
    # Si ambos coinciden, o si no hay precio de VOO, el dato de ES se conserva.
    assert corregir_salto_de_contrato(datos, lunes, lambda _: 607.0) is datos

    def sin_precio(_: date) -> float:
        raise RuntimeError("sin datos")

    assert corregir_salto_de_contrato(datos, lunes, sin_precio) is datos


@pytest.mark.integracion
def test_guarda_y_actualiza_el_cierre(conexion_integracion) -> None:
    conn = conexion_integracion
    serie = mapa_series(conn)["VOO"]
    fecha = date(2026, 12, 15)

    def precio(dia: date, cierre: float) -> dict[str, object]:
        return {
            "serie_id": serie,
            "fecha": dia,
            "apertura": 600,
            "maximo": 610,
            "minimo": 590,
            "cierre": cierre,
            "volumen": 1,
        }

    upsert_precios_diarios(conn, pd.DataFrame([precio(date(2026, 12, 14), 600)]))
    # Sin rango del día no hay predicción, y las alertas deben poder continuar.
    captura = datetime(2026, 12, 15, 13, 0, tzinfo=NUEVA_YORK)
    assert actualizar_en_sesion(conn, 606, captura) is False
    with conn.cursor() as cursor:
        cursor.execute(
            """insert into prediccion_rango (serie_id, fecha_objetivo, momento, version, precio_referencia,
                 rango_esperado_pct, caida_p20_pct, subida_p80_pct, precio_compra, precio_bajo, precio_alto)
               values (%s, %s, 'premarket', 'prueba', 600, 1, -1, 1, 594, 594, 606)""",
            (serie, fecha),
        )
    conn.commit()
    guardar_cierre(conn, fecha, "nocturna")
    guardar_cierre(conn, fecha, "premarket", 0.006, 9)
    assert actualizar_en_sesion(conn, 603, captura)
    assert actualizar_en_sesion(conn, 594, captura)
    with conn.cursor() as cursor:
        cursor.execute(
            "select momento, direccion, variacion_actual_pct from prediccion_cierre order by momento"
        )
        filas = cursor.fetchall()
        assert [fila[:2] for fila in filas] == [
            ("nocturna", "neutral"),
            ("premarket", "alza"),
            ("sesion", "baja"),
        ]
        assert filas[2][2] == pytest.approx(-1)
        # La vista evalúa solo el pronóstico hecho antes de abrir.
        cursor.execute(
            "update prediccion_cierre set generada_en = '2026-12-15 09:15 America/New_York', "
            "fecha_objetivo = '2026-12-11' where momento = 'premarket'"
        )
    upsert_precios_diarios(conn, pd.DataFrame([precio(date(2026, 12, 11), 612)]))
    with conn.cursor() as cursor:
        cursor.execute("select count(*) from v_acierto_cierre")
        assert cursor.fetchone()[0] == 0  # Generada después de la apertura de su día.
        cursor.execute(
            "update prediccion_cierre set generada_en = '2026-12-11 09:15 America/New_York' "
            "where momento = 'premarket'"
        )
        cursor.execute("select acerto, variacion_pct from v_acierto_cierre")
        acerto, variacion = cursor.fetchone()
    assert acerto is True
    assert variacion == pytest.approx(2)
