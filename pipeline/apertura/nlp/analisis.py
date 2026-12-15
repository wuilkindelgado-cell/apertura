"""Análisis breve de noticias para explicar la apertura con Gemini o reglas."""

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta

import httpx

REGISTRO = logging.getLogger(__name__)
TAMANO_LOTE = 20
PATRON_IMPORTANCIA_3 = re.compile(
    r"\b(?:fed|fomc|powell|rate cut|rate hike|interest rate|inflation|cpi|pce|ppi|jobs report|"
    r"payrolls|unemployment|tariff|recession|war|default|shutdown)\b",
    re.IGNORECASE,
)
PATRON_BAJA = re.compile(
    r"\b(?:fall|drop|plunge|slump|selloff|tariff|war|recession|cut forecast|miss|hike)\b",
    re.IGNORECASE,
)
PATRON_SUBE = re.compile(
    r"\b(?:rally|surge|jump|record high|beat|rate cut|cooling inflation|eases)\b",
    re.IGNORECASE,
)
ESQUEMA_RESPUESTA = {
    "type": "ARRAY",
    "items": {
        "type": "OBJECT",
        "properties": {
            "id": {"type": "INTEGER"},
            "resumen_es": {"type": "STRING"},
            "impacto": {"type": "STRING", "enum": ["sube", "baja", "neutral"]},
            "importancia": {"type": "INTEGER"},
            "analisis": {"type": "STRING"},
        },
        "required": ["id", "resumen_es", "impacto", "importancia", "analisis"],
    },
}


def analisis_por_reglas(titulo: str, categoria: str | None) -> dict[str, object]:
    """Clasifica una noticia sin coste cuando Gemini no está disponible."""
    texto = titulo.lower()
    if PATRON_IMPORTANCIA_3.search(texto):
        importancia = 3
    elif categoria in {"fed", "macro", "politica"}:
        importancia = 2
    else:
        importancia = 1
    if PATRON_BAJA.search(texto):
        impacto = "baja"
    elif PATRON_SUBE.search(texto):
        impacto = "sube"
    else:
        impacto = "neutral"
    plantillas = {
        "fed": "Noticia sobre la Reserva Federal: suele mover las tasas y la bolsa.",
        "macro": "Dato económico de EE. UU.: puede cambiar las expectativas sobre tasas y crecimiento.",
        "politica": "Decisión política: puede afectar costos, comercio y la confianza del mercado.",
        "empresas": "Noticia empresarial: puede influir en las acciones y el ánimo del mercado.",
        "global": "Hecho internacional: puede cambiar el riesgo percibido por los inversionistas.",
    }
    return {
        "resumen_es": None,
        "impacto": impacto,
        "importancia": importancia,
        "analisis": plantillas.get(categoria, "Noticia de mercado: su efecto sobre la apertura es incierto."),
        "analizada_por": "reglas",
    }


def _prompt(noticias: Iterable[dict[str, object]]) -> str:
    items = [
        {
            "id": noticia["id"],
            "titulo": noticia["titulo"],
            "fuente": noticia.get("fuente") or "",
            "categoria": noticia.get("categoria") or "",
        }
        for noticia in noticias
    ]
    return (
        "Eres analista de mercados. Para cada titular decide el impacto probable sobre la APERTURA del "
        "S&P 500/VOO. Importancia 3: puede mover el mercado hoy (Fed/tasas, inflación CPI/PCE/PPI, "
        "empleo, aranceles/guerra/crisis o resultados de megacaps); 2: relevante; 1: ruido. "
        "Escribe resumen_es claro para una persona común, máximo 220 caracteres, y analisis de una o dos "
        "frases, máximo 200 caracteres. Si dudas, impacto neutral. Devuelve solo el JSON solicitado.\n\n"
        f"Noticias:\n{json.dumps(items, ensure_ascii=False)}"
    )


def _respuesta_gemini(cliente: httpx.Client, noticias: list[dict[str, object]]) -> list[dict[str, object]]:
    clave = os.environ["GEMINI_API_KEY"]
    modelo = os.getenv("GEMINI_MODELO") or "gemini-flash-latest"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
    carga = {
        "contents": [{"parts": [{"text": _prompt(noticias)}]}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": ESQUEMA_RESPUESTA},
    }
    ultimo_error: Exception | None = None
    for intento in range(2):
        try:
            respuesta = cliente.post(url, headers={"x-goog-api-key": clave}, json=carga, timeout=60)
            respuesta.raise_for_status()
            texto = respuesta.json()["candidates"][0]["content"]["parts"][0]["text"]
            datos = json.loads(texto)
            if not isinstance(datos, list):
                raise ValueError("Gemini no devolvió una lista")
            return [dato for dato in datos if isinstance(dato, dict)]
        except httpx.HTTPStatusError as error:
            ultimo_error = error
            if (error.response.status_code == 429 or error.response.status_code >= 500) and intento == 0:
                continue
            break
        except (httpx.HTTPError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            ultimo_error = error
            break
    raise RuntimeError("Gemini no pudo analizar el lote") from ultimo_error


def _guardar(conn, analisis: list[dict[str, object]]) -> int:
    if not analisis:
        return 0
    with conn.cursor() as cursor:
        cursor.executemany(
            """update public.noticia
               set resumen_es = %(resumen_es)s, impacto = %(impacto)s, importancia = %(importancia)s,
                   analisis = %(analisis)s, analizada_por = %(analizada_por)s, analizada_en = now()
               where id = %(id)s""",
            analisis,
        )
    conn.commit()
    return len(analisis)


def _analizar_lote(
    cliente: httpx.Client | None, noticias: list[dict[str, object]]
) -> list[dict[str, object]]:
    if os.getenv("GEMINI_API_KEY"):
        try:
            respuesta = _respuesta_gemini(cliente or httpx.Client(), noticias)
            por_id = {int(dato["id"]): dato for dato in respuesta if "id" in dato}
            if set(por_id) != {int(noticia["id"]) for noticia in noticias}:
                raise ValueError("Gemini no devolvió todas las noticias del lote")
            resultado = []
            for noticia in noticias:
                dato = por_id[int(noticia["id"])]
                impacto = dato.get("impacto")
                importancia = dato.get("importancia")
                if impacto not in {"sube", "baja", "neutral"} or importancia not in {1, 2, 3}:
                    raise ValueError("Gemini devolvió valores fuera del esquema")
                resultado.append(
                    {
                        "id": noticia["id"],
                        "resumen_es": str(dato.get("resumen_es", ""))[:220] or None,
                        "impacto": impacto,
                        "importancia": importancia,
                        "analisis": str(dato.get("analisis", ""))[:200],
                        "analizada_por": "gemini",
                    }
                )
            return resultado
        except Exception as error:  # El respaldo no debe detener el job de noticias.
            REGISTRO.warning("Gemini falló; se aplican reglas: %s", error)
    return [
        {"id": noticia["id"], **analisis_por_reglas(str(noticia["titulo"]), noticia.get("categoria"))}
        for noticia in noticias
    ]


def analizar_pendientes(conn, cliente: httpx.Client | None = None, limite: int = 40) -> int:
    """Analiza hasta ``limite`` noticias recientes en lotes de veinte y guarda el resultado."""
    if limite <= 0:
        return 0
    with conn.cursor() as cursor:
        cursor.execute(
            """select n.id, n.titulo, n.categoria, f.nombre
               from public.noticia n left join public.fuente f on f.id = n.fuente_id
               where n.analizada_en is null and n.publicada_en >= %s
               order by n.publicada_en desc limit %s""",
            (datetime.now(UTC) - timedelta(hours=48), limite),
        )
        noticias = [
            {"id": fila[0], "titulo": fila[1], "categoria": fila[2], "fuente": fila[3]}
            for fila in cursor.fetchall()
        ]
    total = 0
    for inicio in range(0, len(noticias), TAMANO_LOTE):
        lote = noticias[inicio : inicio + TAMANO_LOTE]
        total += _guardar(conn, _analizar_lote(cliente, lote))
    return total
