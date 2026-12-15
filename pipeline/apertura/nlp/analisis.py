"""Análisis breve de noticias para explicar la apertura con Gemini o reglas."""

from __future__ import annotations

import json
import logging
import os
import re
import time
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta

import httpx

REGISTRO = logging.getLogger(__name__)
TAMANO_LOTE = 20
ESPERA_REINTENTO_S = 10  # si todos los modelos están saturados, se espera y se reintenta el principal
PATRON_IMPORTANCIA_3 = re.compile(
    r"\b(?:fed|fomc|powell|rate cut|rate hike|interest rate|inflation|cpi|pce|ppi|jobs report|"
    r"payrolls|unemployment|tariff|recession|war|default|shutdown)\b",
    re.IGNORECASE,
)
PATRON_BAJA = re.compile(
    r"\b(?:fall(?:s|ing)?|fell|drop(?:s|ped|ping)?|plunge(?:s|d|ing)?|slump(?:s|ed|ing)?|"
    r"slide(?:s|d|ing)?|sink(?:s|ing)?|sank|tumble(?:s|d|ing)?|lower|loss(?:es)?|"
    r"erase(?:s|d|ing)?|sell-?off|tariff(?:s)?|war|recession|miss(?:es|ed|ing)?|"
    r"downgrade(?:s|d|ing)?|hike(?:s|d|ing)?|fear(?:s)?|worr(?:y|ies)|"
    r"weigh(?:s|ed|ing)?|hot inflation|layoff(?:s)?)\b",
    re.IGNORECASE,
)
PATRON_SUBE = re.compile(
    r"\b(?:climb(?:s|ed|ing)?|rise(?:s)?|rising|higher|gain(?:s|ed|ing)?|"
    r"rebound(?:s|ed|ing)?|rall(?:y|ies|ied|ying)|surge(?:s|d|ing)?|jump(?:s|ed|ing)?|"
    r"soar(?:s|ed|ing)?|lift(?:s|ed|ing)?|record high(?:s)?|beat(?:s)?|"
    r"upgrade(?:s|d|ing)?|rate cut(?:s)?|cooling inflation|ease(?:s|d|ing)?|"
    r"optimism|boost(?:s|ed|ing)?)\b",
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
    baja = bool(PATRON_BAJA.search(texto))
    sube = bool(PATRON_SUBE.search(texto))
    if baja and sube:
        impacto = "neutral"
    elif baja:
        impacto = "baja"
    elif sube:
        impacto = "sube"
    else:
        impacto = "neutral"
    motivos = {
        "fed": "las decisiones sobre tasas cambian el costo de pedir dinero",
        "macro": "los datos económicos cambian las expectativas de crecimiento y tasas",
        "politica": "las decisiones públicas pueden elevar costos o frenar el comercio",
        "empresas": "los resultados empresariales influyen en las acciones y el ánimo del mercado",
        "global": "los eventos mundiales cambian la incertidumbre de quienes invierten",
    }
    motivo = motivos.get(categoria, "la noticia puede cambiar el ánimo de quienes invierten")
    if impacto == "sube":
        analisis = f"Positiva para la bolsa: {motivo}, lo que podría empujar la apertura al alza."
    elif impacto == "baja":
        analisis = f"Negativa para la bolsa: {motivo}, lo que podría presionar la apertura a la baja."
    else:
        analisis = f"Efecto incierto: {motivo}; por sí sola no marca una dirección clara."
    return {
        "resumen_es": None,
        "impacto": impacto,
        "importancia": importancia,
        "analisis": analisis[:200],
        "analizada_por": "reglas",
    }


def traducir_es(cliente: httpx.Client, textos: list[str]) -> list[str | None]:
    """Traduce titulares públicos al español sin detener el lote si el servicio falla."""
    traducciones: list[str | None] = []
    error_registrado = False
    for texto in textos:
        try:
            respuesta = cliente.get(
                "https://translate.googleapis.com/translate_a/single",
                params={"client": "gtx", "sl": "auto", "tl": "es", "dt": "t", "q": texto},
                timeout=15,
            )
            respuesta.raise_for_status()
            datos = respuesta.json()
            if not isinstance(datos, list) or not datos or not isinstance(datos[0], list):
                raise ValueError("Respuesta de traducción con formato inesperado")
            segmentos: list[str] = []
            for segmento in datos[0]:
                if not isinstance(segmento, list) or not segmento:
                    raise ValueError("Segmento de traducción con formato inesperado")
                if segmento[0] is not None and not isinstance(segmento[0], str):
                    raise ValueError("Texto de traducción con formato inesperado")
                if segmento[0]:
                    segmentos.append(segmento[0])
            traducciones.append("".join(segmentos)[:220])
        except Exception as error:  # El respaldo público no debe detener el job de noticias.
            if not error_registrado:
                REGISTRO.warning("La traducción de respaldo falló; se conserva el título original: %s", error)
                error_registrado = True
            traducciones.append(None)
    return traducciones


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
    modelos = list(
        dict.fromkeys(
            [
                os.getenv("GEMINI_MODELO") or "gemini-flash-latest",
                os.getenv("GEMINI_MODELO_RESPALDO") or "gemini-flash-lite-latest",
            ]
        )
    )
    carga = {
        "contents": [{"parts": [{"text": _prompt(noticias)}]}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": ESQUEMA_RESPUESTA},
    }
    ultimo_error: Exception | None = None
    # La saturación de Google (503) suele durar segundos: tras probar todos, una espera y un último intento.
    intentos = [*modelos, modelos[0]]
    for numero, modelo in enumerate(intentos):
        if numero == len(modelos):
            time.sleep(ESPERA_REINTENTO_S)
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
        try:
            respuesta = cliente.post(url, headers={"x-goog-api-key": clave}, json=carga, timeout=60)
            respuesta.raise_for_status()
            texto = respuesta.json()["candidates"][0]["content"]["parts"][0]["text"]
            datos = json.loads(texto)
            if not isinstance(datos, list):
                raise ValueError("Gemini no devolvió una lista")
            REGISTRO.info("Gemini respondió con el modelo %s", modelo)
            return [dato for dato in datos if isinstance(dato, dict)]
        except httpx.HTTPStatusError as error:
            ultimo_error = error
            codigo = error.response.status_code
            if codigo in {404, 429} or codigo >= 500:  # 404: el modelo se retiró, probar el respaldo
                continue
            if codigo in {400, 401, 403}:
                REGISTRO.warning("Gemini respondió con código %s", codigo)
            break
        except httpx.TimeoutException as error:
            ultimo_error = error
            continue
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
    resultado = [
        {"id": noticia["id"], **analisis_por_reglas(str(noticia["titulo"]), noticia.get("categoria"))}
        for noticia in noticias
    ]
    titulos = [str(noticia["titulo"]) for noticia in noticias]
    if cliente is None:
        with httpx.Client() as cliente_traduccion:
            traducciones = traducir_es(cliente_traduccion, titulos)
    else:
        traducciones = traducir_es(cliente, titulos)
    for fila, traduccion in zip(resultado, traducciones, strict=True):
        fila["resumen_es"] = traduccion
    return resultado


def analizar_pendientes(conn, cliente: httpx.Client | None = None, limite: int = 40) -> int:
    """Analiza hasta ``limite`` noticias recientes en lotes de veinte y guarda el resultado."""
    if limite <= 0:
        return 0
    condicion_analisis = (
        "n.analizada_en is null or n.analizada_por = 'reglas'"
        if os.getenv("GEMINI_API_KEY")
        else "n.analizada_en is null or (n.analizada_por = 'reglas' and n.resumen_es is null)"
    )
    with conn.cursor() as cursor:
        cursor.execute(
            f"""select n.id, n.titulo, n.categoria, f.nombre
               from public.noticia n left join public.fuente f on f.id = n.fuente_id
               where n.publicada_en >= %s and ({condicion_analisis})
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
