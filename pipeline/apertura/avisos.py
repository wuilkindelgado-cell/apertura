"""Envío de avisos Web Push para las noticias y predicciones de Oráculo Bursátil."""

from __future__ import annotations

import json
import logging
import os
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from pywebpush import WebPushException, webpush

REGISTRO = logging.getLogger(__name__)
ZONA_ET = ZoneInfo("America/New_York")


def _estado_error(error: Exception) -> int | None:
    respuesta = getattr(error, "response", None)
    return getattr(respuesta, "status_code", None) or getattr(error, "status_code", None)


def enviar(
    conn,
    tipo: str,
    titulo: str,
    cuerpo: str,
    url: str = "/",
    enviar_fn=webpush,
    endpoint: str | None = None,
) -> int:
    """Envía un aviso al tipo elegido o a un endpoint y elimina suscripciones vencidas."""
    clave = os.getenv("VAPID_PRIVATE_KEY")
    if not clave:
        REGISTRO.info("No se envían avisos: VAPID_PRIVATE_KEY no está configurada")
        return 0
    with conn.cursor() as cursor:
        if endpoint is None:
            cursor.execute(
                """select endpoint, p256dh, auth from public.dispositivo_push
                   where avisos ->> %s = 'true'""",
                (tipo,),
            )
        else:
            cursor.execute(
                """select endpoint, p256dh, auth from public.dispositivo_push
                   where endpoint = %s""",
                (endpoint,),
            )
        dispositivos = cursor.fetchall()
    enviados = 0
    for endpoint, p256dh, auth in dispositivos:
        try:
            enviar_fn(
                subscription_info={"endpoint": endpoint, "keys": {"p256dh": p256dh, "auth": auth}},
                data=json.dumps({"title": titulo, "body": cuerpo, "url": url, "tag": tipo}),
                vapid_private_key=clave,
                vapid_claims={"sub": os.getenv("VAPID_SUBJECT") or "https://apertura-five.vercel.app"},
                ttl=3600,
            )
            enviados += 1
        except WebPushException as error:
            estado = _estado_error(error)
            with conn.cursor() as cursor:
                if estado in {404, 410}:
                    cursor.execute("delete from public.dispositivo_push where endpoint = %s", (endpoint,))
                else:
                    cursor.execute(
                        "update public.dispositivo_push set ultimo_error = %s where endpoint = %s",
                        (str(error), endpoint),
                    )
            REGISTRO.warning("No se pudo enviar push a un dispositivo: %s", error)
        except Exception as error:
            with conn.cursor() as cursor:
                cursor.execute(
                    "update public.dispositivo_push set ultimo_error = %s where endpoint = %s",
                    (str(error), endpoint),
                )
            REGISTRO.warning("Error inesperado al enviar push: %s", error)
    conn.commit()
    return enviados


def _resumen_corto(resumen: str | None, titulo: str) -> str:
    """Reduce el titular de un aviso para que se lea completo en el teléfono."""
    texto = resumen or titulo
    return " ".join(texto.split()[:12])[:120]


def avisar_noticias_importantes(conn, enviar_fn=webpush) -> int:
    """Avisa las tres noticias recientes de importancia máxima y las marca como tratadas."""
    with conn.cursor() as cursor:
        cursor.execute(
            """select id, titulo, resumen_es, impacto, analisis
               from public.noticia
               where importancia = 3 and notificada_en is null
                 and publicada_en >= %s
               order by publicada_en desc limit 3""",
            (datetime.now(UTC) - timedelta(hours=3),),
        )
        noticias = cursor.fetchall()
    enviados = 0
    verbos = {"sube": "suba", "baja": "baje", "neutral": "se mueva"}
    for noticia_id, titulo, resumen, impacto, analisis in noticias:
        cuerpo = f"Puede hacer que la bolsa {verbos.get(impacto, 'se mueva')}: {analisis or ''}".strip()
        enviados += enviar(
            conn,
            "noticias",
            f"🔴 {_resumen_corto(resumen, titulo)}",
            cuerpo,
            "/?pestana=noticias",
            enviar_fn=enviar_fn,
        )
        with conn.cursor() as cursor:
            cursor.execute("update public.noticia set notificada_en = now() where id = %s", (noticia_id,))
        conn.commit()
    return enviados


def avisar_senal(conn, enviar_fn=webpush) -> int:
    """Envía el aviso de la última predicción premarket de VOO del día en Nueva York."""
    hoy = datetime.now(ZONA_ET).date()
    with conn.cursor() as cursor:
        cursor.execute(
            """select p.direccion, p.prob_alza, p.rango_bajo_pct, p.rango_alto_pct
               from public.prediccion p join public.serie s on s.id = p.serie_id
               where s.codigo = 'VOO' and p.momento = 'premarket' and p.fecha_objetivo = %s
               order by p.generada_en desc, p.id desc limit 1""",
            (hoy,),
        )
        prediccion = cursor.fetchone()
    if prediccion is None:
        REGISTRO.info("No hay predicción premarket de VOO para avisar")
        return 0
    with conn.cursor() as cursor:
        cursor.execute(
            """select c.direccion, c.prob_alza
               from public.prediccion_cierre c join public.serie s on s.id = c.serie_id
               where s.codigo = 'VOO' and c.momento = 'premarket' and c.fecha_objetivo = %s""",
            (hoy,),
        )
        cierre = cursor.fetchone()
    direccion, prob_alza, bajo, alto = prediccion
    if direccion == "alza":
        titulo = "VOO: probablemente abra SUBIENDO"
        acierto = float(prob_alza) * 100
    elif direccion == "baja":
        titulo = "VOO: probablemente abra BAJANDO"
        acierto = (1 - float(prob_alza)) * 100
    else:
        titulo = "VOO: apertura sin señal clara"
        acierto = 50
    cuerpo = f"Apertura entre {float(bajo):+.2f} % y {float(alto):+.2f} %"
    cuerpo += "." if direccion == "neutral" else f" ({acierto:.0f} % de confianza)."
    if cierre is not None:
        direccion_cierre, prob_cierre = str(cierre[0]), float(cierre[1])
        if direccion_cierre == "neutral":
            cuerpo += " Cierre: sin señal clara."
        else:
            verbo = "arriba" if direccion_cierre == "alza" else "abajo"
            cuerpo += f" Cierre: {verbo} de ayer ({max(prob_cierre, 1 - prob_cierre):.0%} de confianza)."
    return enviar(conn, "senal", titulo, cuerpo, enviar_fn=enviar_fn)
