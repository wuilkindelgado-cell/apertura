from __future__ import annotations

import httpx
import pytest
from pywebpush import WebPushException

from apertura.avisos import avisar_noticias_importantes, enviar


def _insertar_dispositivo(conn, endpoint: str, avisos: str) -> None:
    with conn.cursor() as cursor:
        cursor.execute(
            """insert into public.dispositivo_push (endpoint, p256dh, auth, avisos)
               values (%s, 'p256dh', 'auth', %s::jsonb)""",
            (endpoint, avisos),
        )
    conn.commit()


@pytest.mark.integracion
def test_enviar_filtra_por_tipo(conexion_integracion, monkeypatch) -> None:
    monkeypatch.setenv("VAPID_PRIVATE_KEY", "clave")
    _insertar_dispositivo(conexion_integracion, "https://push.prueba/noticias", '{"noticias": true}')
    _insertar_dispositivo(conexion_integracion, "https://push.prueba/senal", '{"senal": true}')
    enviados = []

    assert (
        enviar(
            conexion_integracion,
            "noticias",
            "Título",
            "Cuerpo",
            enviar_fn=lambda **kwargs: enviados.append(kwargs),
        )
        == 1
    )
    assert enviados[0]["subscription_info"]["endpoint"] == "https://push.prueba/noticias"


@pytest.mark.integracion
def test_enviar_borra_suscripcion_410(conexion_integracion, monkeypatch) -> None:
    monkeypatch.setenv("VAPID_PRIVATE_KEY", "clave")
    endpoint = "https://push.prueba/vencido"
    _insertar_dispositivo(conexion_integracion, endpoint, '{"noticias": true}')

    def vencido(**_kwargs) -> None:
        raise WebPushException("vencido", response=httpx.Response(410))

    assert enviar(conexion_integracion, "noticias", "Título", "Cuerpo", enviar_fn=vencido) == 0
    with conexion_integracion.cursor() as cursor:
        cursor.execute("select count(*) from public.dispositivo_push where endpoint = %s", (endpoint,))
        assert cursor.fetchone()[0] == 0


@pytest.mark.integracion
def test_enviar_no_hace_nada_sin_clave(conexion_integracion, monkeypatch) -> None:
    monkeypatch.delenv("VAPID_PRIVATE_KEY", raising=False)
    _insertar_dispositivo(conexion_integracion, "https://push.prueba/sin-clave", '{"noticias": true}')

    assert enviar(conexion_integracion, "noticias", "Título", "Cuerpo", enviar_fn=lambda **_: 1) == 0


@pytest.mark.integracion
def test_aviso_importante_marca_noticia(conexion_integracion, monkeypatch) -> None:
    monkeypatch.setenv("VAPID_PRIVATE_KEY", "clave")
    with conexion_integracion.cursor() as cursor:
        cursor.execute(
            """insert into public.noticia
               (titulo, url, publicada_en, categoria, importancia, impacto, analisis)
               values ('Inflation report surprises markets', 'https://prueba.test/inflacion', now(),
                       'macro', 3, 'baja', 'Puede aumentar las tasas.') returning id"""
        )
        noticia_id = cursor.fetchone()[0]
    conexion_integracion.commit()

    assert avisar_noticias_importantes(conexion_integracion, enviar_fn=lambda **_: None) == 0
    with conexion_integracion.cursor() as cursor:
        cursor.execute("select notificada_en is not null from public.noticia where id = %s", (noticia_id,))
        assert cursor.fetchone()[0] is True
