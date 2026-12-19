from __future__ import annotations

from datetime import UTC, datetime

import pytest

from apertura.alertas import guardar_precio_actual, mercado_abierto, precio_actual_voo, revisar_alertas


class CursorFalso:
    def __init__(self, conexion: ConexionFalsa) -> None:
        self.conexion = conexion
        self.resultado: list[tuple[object, ...]] = []

    def __enter__(self) -> CursorFalso:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def execute(self, consulta: str, parametros: tuple[object, ...] = ()) -> None:
        consulta_normalizada = " ".join(consulta.split())
        if "from public.alerta_precio a" in consulta_normalizada:
            self.resultado = [
                (alerta["id"], alerta["tipo"], alerta["umbral"], alerta["ultima_vez"], alerta["endpoint"])
                for alerta in self.conexion.alertas
                if alerta["activa"]
            ]
        elif "from public.dispositivo_push" in consulta_normalizada:
            endpoint = parametros[0]
            self.resultado = [(endpoint, "p256dh", "auth")] if endpoint in self.conexion.endpoints else []
        elif consulta_normalizada.startswith("update public.alerta_precio"):
            desactivar, alerta_id = parametros
            for alerta in self.conexion.alertas:
                if alerta["id"] == alerta_id:
                    alerta["activa"] = not bool(desactivar)
                    # La misma fecha que la fixture ahora: la prueba no depende del reloj real.
                    alerta["ultima_vez"] = datetime(2026, 12, 15, 15, 0, tzinfo=UTC)
            self.resultado = []
        else:
            raise AssertionError(f"Consulta inesperada: {consulta_normalizada}")

    def fetchall(self) -> list[tuple[object, ...]]:
        return self.resultado


class ConexionFalsa:
    def __init__(self, alertas: list[dict[str, object]]) -> None:
        self.alertas = alertas
        self.endpoints = {str(alerta["endpoint"]) for alerta in alertas}

    def cursor(self) -> CursorFalso:
        return CursorFalso(self)

    def commit(self) -> None:
        return None


@pytest.fixture
def ahora() -> datetime:
    return datetime(2026, 12, 15, 15, 0, tzinfo=UTC)  # 10:00 ET, martes.


def _alerta(
    id_: int, tipo: str, umbral: float | None, endpoint: str = "https://push.prueba/uno"
) -> dict[str, object]:
    return {
        "id": id_,
        "tipo": tipo,
        "umbral": umbral,
        "activa": True,
        "ultima_vez": None,
        "endpoint": endpoint,
    }


def test_bajo_y_alto_se_desactivan_y_no_se_repiten(monkeypatch, ahora) -> None:
    monkeypatch.setenv("VAPID_PRIVATE_KEY", "clave")
    conexion = ConexionFalsa([_alerta(1, "bajo", 600), _alerta(2, "alto", 590)])
    enviados: list[str] = []

    def enviar_falso(**kwargs: object) -> None:
        enviados.append(str(kwargs["data"]))

    assert revisar_alertas(conexion, 595, 600, None, ahora, enviar_fn=enviar_falso) == 2
    assert [alerta["activa"] for alerta in conexion.alertas] == [False, False]
    assert revisar_alertas(conexion, 595, 600, None, ahora, enviar_fn=enviar_falso) == 0
    assert len(enviados) == 2


def test_compra_y_movimiento_solo_una_vez_por_dia(monkeypatch, ahora) -> None:
    monkeypatch.setenv("VAPID_PRIVATE_KEY", "clave")
    conexion = ConexionFalsa([_alerta(1, "compra", None), _alerta(2, "movimiento", 2)])
    enviados: list[str] = []

    assert (
        revisar_alertas(
            conexion,
            588,
            600,
            590,
            ahora,
            enviar_fn=lambda **kwargs: enviados.append(str(kwargs["data"])),
        )
        == 2
    )
    assert revisar_alertas(conexion, 588, 600, 590, ahora, enviar_fn=lambda **_: None) == 0
    assert [alerta["activa"] for alerta in conexion.alertas] == [True, True]
    assert any("comprar barato" in aviso for aviso in enviados)
    assert any("-2.00 %" in aviso for aviso in enviados)


def test_mercado_abierto_respeta_dia_y_horario(ahora) -> None:
    assert mercado_abierto(ahora)
    assert not mercado_abierto(datetime(2026, 12, 15, 14, 29, tzinfo=UTC))
    assert not mercado_abierto(datetime(2026, 12, 19, 15, 0, tzinfo=UTC))  # sábado ET


def test_precio_actual_conserva_la_hora_de_la_ultima_barra(monkeypatch) -> None:
    import pandas as pd

    barras = pd.DataFrame(
        {"Close": [600.0, 601.25]},
        index=pd.to_datetime(["2026-12-15T14:58:00Z", "2026-12-15T14:59:00Z"]),
    )
    monkeypatch.setattr("apertura.alertas.yf.download", lambda *_args, **_kwargs: barras)

    precio, capturado_en = precio_actual_voo()

    assert precio == 601.25
    assert capturado_en == datetime(2026, 12, 15, 14, 59, tzinfo=UTC)


def test_guardar_precio_actual_no_interrumpe_si_no_existe_serie(monkeypatch, caplog) -> None:
    monkeypatch.setattr("apertura.alertas.mapa_series", lambda _conn: {})

    assert not guardar_precio_actual(object(), 601.25, datetime(2026, 12, 15, 14, 59, tzinfo=UTC))
    assert "no existe la serie VOO" in caplog.text


def test_guardar_precio_actual_no_interrumpe_si_falla_la_base(monkeypatch, caplog) -> None:
    monkeypatch.setattr("apertura.alertas.mapa_series", lambda _conn: {"VOO": 7})
    monkeypatch.setattr(
        "apertura.alertas.insertar_precio_puntual",
        lambda *_args: (_ for _ in ()).throw(RuntimeError("base caída")),
    )

    assert not guardar_precio_actual(object(), 601.25, datetime(2026, 12, 15, 14, 59, tzinfo=UTC))
    assert "No se pudo guardar el precio puntual" in caplog.text


@pytest.mark.integracion
def test_revisar_alertas_con_postgres(conexion_integracion, monkeypatch, ahora) -> None:
    monkeypatch.setenv("VAPID_PRIVATE_KEY", "clave")
    with conexion_integracion.cursor() as cursor:
        cursor.execute(
            """insert into public.dispositivo_push (endpoint, p256dh, auth)
               values ('https://push.prueba/alerta-real', 'clave', 'auth') returning id"""
        )
        dispositivo_id = cursor.fetchone()[0]
        cursor.execute(
            """insert into public.alerta_precio (dispositivo_id, tipo, umbral)
               values (%s, 'bajo', 600)""",
            (dispositivo_id,),
        )
    conexion_integracion.commit()
    enviados: list[object] = []
    assert (
        revisar_alertas(
            conexion_integracion, 599, 600, None, ahora, enviar_fn=lambda **kwargs: enviados.append(kwargs)
        )
        == 1
    )
    assert len(enviados) == 1
    with conexion_integracion.cursor() as cursor:
        cursor.execute("select activa, ultima_vez is not null from public.alerta_precio")
        assert cursor.fetchone() == (False, True)


@pytest.mark.integracion
def test_rpc_alertas_aisla_el_endpoint(conexion_integracion) -> None:
    with conexion_integracion.cursor() as cursor:
        cursor.execute(
            """insert into public.dispositivo_push (endpoint, p256dh, auth)
               values ('https://push.prueba/rpc-uno', 'clave', 'auth'),
                      ('https://push.prueba/rpc-dos', 'clave', 'auth')"""
        )
        cursor.execute("set role anon")
        cursor.execute("select public.guardar_alerta('https://push.prueba/rpc-uno', 'bajo', 600)")
        alerta_uno = cursor.fetchone()[0]
        cursor.execute("select public.guardar_alerta('https://push.prueba/rpc-dos', 'alto', 660)")
        alerta_dos = cursor.fetchone()[0]
        cursor.execute("select id from public.listar_alertas('https://push.prueba/rpc-uno')")
        assert cursor.fetchall() == [(alerta_uno,)]
        cursor.execute("select public.borrar_alerta('https://push.prueba/rpc-uno', %s)", (alerta_dos,))
        cursor.execute("select id from public.listar_alertas('https://push.prueba/rpc-dos')")
        assert cursor.fetchall() == [(alerta_dos,)]
        cursor.execute("reset role")
