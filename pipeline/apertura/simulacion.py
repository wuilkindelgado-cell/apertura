"""Paper trading diario de las carteras simuladas."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import psycopg

from apertura.calendario_bursatil import dia_de_mercado_anterior
from apertura.db import mapa_series, registrar_ejecucion

REGISTRO = logging.getLogger(__name__)
COMISION = Decimal("0")


@dataclass(frozen=True)
class OperacionCalculada:
    """Valores de una operación listos para guardar en la base de datos."""

    accion: str
    precio_entrada: Decimal | None
    precio_salida: Decimal | None
    cantidad: Decimal | None
    comision: Decimal
    ganancia: Decimal


def calcular_operacion(
    capital_disponible: Decimal,
    prob_alza: float,
    umbral_prob: float,
    precio_entrada: Decimal | None = None,
    precio_salida: Decimal | None = None,
    dividendo: Decimal = Decimal("0"),
    comision: Decimal = COMISION,
) -> OperacionCalculada:
    """Aplica la regla nocturna y calcula una compra con capital reinvertido."""
    if prob_alza <= umbral_prob:
        # Sin operar: se guardan los precios de referencia (si se conocen) para la curva de
        # "comprar y mantener", pero sin cantidad ni ganancia.
        return OperacionCalculada("sin_operar", precio_entrada, precio_salida, None, comision, Decimal("0"))
    if precio_entrada is None or precio_salida is None:
        raise ValueError("Faltan precios para calcular una compra simulada")
    if precio_entrada <= 0:
        raise ValueError("El precio de entrada debe ser mayor que cero")
    cantidad = capital_disponible / precio_entrada
    ganancia = cantidad * (precio_salida + dividendo - precio_entrada) - comision
    return OperacionCalculada("compra", precio_entrada, precio_salida, cantidad, comision, ganancia)


def asegurar_carteras(conn: psycopg.Connection) -> int:
    """Crea las carteras iniciales faltantes para todos los perfiles y activos objetivo."""
    with conn.cursor() as cursor:
        cursor.execute(
            """insert into public.cartera_simulada
                 (perfil_id, serie_id, nombre, capital_inicial, umbral_prob)
               select p.id, s.id,
                      case s.codigo
                        when 'VOO' then 'VOO'
                        when 'ES=F' then 'Futuros ES'
                        else s.nombre
                      end,
                      10000, 0.55
               from public.perfil p
               cross join public.serie s
               where s.es_objetivo
               on conflict (perfil_id, serie_id) do nothing"""
        )
        creadas = cursor.rowcount
    conn.commit()
    return creadas


def _precios_de_compra(
    conn: psycopg.Connection, codigo: str, fecha: date
) -> tuple[Decimal, Decimal, Decimal]:
    """Obtiene cierre previo, apertura y dividendo del activo usado como precio."""
    codigo_precio = "VOO" if codigo == "VOO" else "SPY" if codigo == "ES=F" else codigo
    serie_id = mapa_series(conn).get(codigo_precio)
    if serie_id is None:
        raise RuntimeError(f"No existe la serie de precios {codigo_precio} para {codigo}")
    anterior = dia_de_mercado_anterior(fecha)
    with conn.cursor() as cursor:
        cursor.execute(
            """select fecha, apertura, cierre from public.precio_diario
               where serie_id = %s and fecha = any(%s)""",
            (serie_id, [anterior, fecha]),
        )
        precios = {fila[0]: fila[1:] for fila in cursor.fetchall()}
        cursor.execute(
            "select coalesce(sum(monto), 0) from public.dividendo where serie_id = %s and fecha = %s",
            (serie_id, fecha),
        )
        dividendo = cursor.fetchone()[0]
    if (
        anterior not in precios
        or precios[anterior][1] is None
        or fecha not in precios
        or precios[fecha][0] is None
    ):
        raise RuntimeError(
            f"Faltan precios para la compra simulada de {codigo} del {fecha}: "
            f"se necesita el cierre de {codigo_precio} del {anterior} y la apertura del {fecha}"
        )
    return Decimal(precios[anterior][1]), Decimal(precios[fecha][0]), Decimal(dividendo)


def simular_dia(conn: psycopg.Connection, fecha: date) -> int:
    """Registra la operación de cada cartera cuya apertura ya se conoce."""
    with conn.cursor() as cursor:
        cursor.execute(
            """select c.id, c.capital_inicial, c.umbral_prob, s.codigo,
                      p.id, p.prob_alza,
                      coalesce((
                        select sum(o.ganancia) from public.operacion_simulada o
                        where o.cartera_id = c.id and o.fecha < %s
                      ), 0) as ganancias_anteriores
               from public.cartera_simulada c
               join public.serie s on s.id = c.serie_id
               left join lateral (
                 select pr.id, pr.prob_alza
                 from public.prediccion pr
                 join public.modelo m on m.id = pr.modelo_id
                 where pr.serie_id = c.serie_id
                   and pr.fecha_objetivo = %s
                   and pr.momento = 'nocturna'
                   and m.activo
                 order by m.entrenado_en desc nulls last, pr.generada_en desc, pr.id desc
                 limit 1
               ) p on true
               order by c.id""",
            (fecha, fecha),
        )
        carteras = cursor.fetchall()

    procesadas = 0
    for cartera_id, capital_inicial, umbral, codigo, prediccion_id, prob_alza, ganancias in carteras:
        if prediccion_id is None:
            REGISTRO.info(
                "No hay predicción nocturna para %s del %s; no se registra operación", codigo, fecha
            )
            continue
        capital_disponible = Decimal(capital_inicial) + Decimal(ganancias)
        compra = float(prob_alza) > float(umbral)
        try:
            entrada, salida, dividendo = _precios_de_compra(conn, codigo, fecha)
        except RuntimeError:
            if compra:
                raise
            entrada, salida, dividendo = None, None, Decimal("0")
        operacion = calcular_operacion(
            capital_disponible, float(prob_alza), float(umbral), entrada, salida, dividendo
        )
        with conn.cursor() as cursor:
            cursor.execute(
                """insert into public.operacion_simulada
                     (cartera_id, prediccion_id, fecha, accion, precio_entrada, precio_salida,
                      cantidad, comision, ganancia)
                   values (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                   on conflict (cartera_id, fecha) do update set
                     prediccion_id = excluded.prediccion_id, accion = excluded.accion,
                     precio_entrada = excluded.precio_entrada, precio_salida = excluded.precio_salida,
                     cantidad = excluded.cantidad, comision = excluded.comision,
                     ganancia = excluded.ganancia""",
                (
                    cartera_id,
                    prediccion_id,
                    fecha,
                    operacion.accion,
                    operacion.precio_entrada,
                    operacion.precio_salida,
                    operacion.cantidad,
                    operacion.comision,
                    operacion.ganancia,
                ),
            )
        procesadas += 1
    conn.commit()
    return procesadas


def ejecutar_simulacion(conn: psycopg.Connection, fecha: date) -> int:
    """Asegura las carteras y registra el paper trading como una tarea del pipeline."""
    with registrar_ejecucion(conn, "paper-trading") as ejecucion:
        asegurar_carteras(conn)
        ejecucion.registros = simular_dia(conn, fecha)
    return ejecucion.registros
