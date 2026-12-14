"""Generación del informe Markdown de resultados del backtest."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd


def _porcentaje(valor: object) -> str:
    return "—" if pd.isna(valor) else f"{float(valor) * 100:.1f} %"


def _numero(valor: object) -> str:
    return "—" if pd.isna(valor) else f"{float(valor):.3f}"


def _tabla(datos: pd.DataFrame) -> str:
    if datos.empty:
        return "No hubo observaciones evaluables para este momento."
    columnas = [
        "periodo",
        "modelo",
        "dias",
        "pct_senal",
        "acierto",
        "ic95_inferior",
        "ic95_superior",
        "auc",
        "brier",
        "cobertura_80",
        "cobertura_80_sin_conformal",
        "ancho_medio",
        "acierto_siempre_alza",
        "acierto_ayer",
        "acierto_futuros",
    ]
    salida = [
        "| Período | Modelo | Días | Señal | Acierto (IC 95 %) | AUC | Brier | "
        "Cobertura CQR 80 % | Sin CQR | Ancho | Siempre alza | Ayer | Futuros |",
        "|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for _, fila in datos.reindex(columns=columnas).iterrows():
        ic = f"{_porcentaje(fila.ic95_inferior)}–{_porcentaje(fila.ic95_superior)}"
        celdas = [
            fila.periodo,
            fila.modelo,
            int(fila.dias),
            _porcentaje(fila.pct_senal),
            f"{_porcentaje(fila.acierto)} ({ic})",
            _numero(fila.auc),
            _numero(fila.brier),
            _porcentaje(fila.cobertura_80),
            _porcentaje(fila.cobertura_80_sin_conformal),
            _porcentaje(fila.ancho_medio),
            _porcentaje(fila.acierto_siempre_alza),
            _porcentaje(fila.acierto_ayer),
            _porcentaje(fila.acierto_futuros),
        ]
        salida.append("| " + " | ".join(map(str, celdas)) + " |")
    return "\n".join(salida)


def _conclusion(datos: pd.DataFrame) -> str:
    if datos.empty or not {"periodo", "modelo"}.issubset(datos.columns):
        return "No hay suficientes días evaluables; no se puede afirmar ventaja frente a una línea base."
    total = datos.loc[(datos.get("periodo") == "Total") & (datos.get("modelo") == "lightgbm_calibrado")]
    if total.empty:
        return "No hay suficientes días evaluables; no se puede afirmar ventaja frente a una línea base."
    fila = total.iloc[0]
    bases = [
        x
        for x in (fila.get("acierto_siempre_alza"), fila.get("acierto_ayer"), fila.get("acierto_futuros"))
        if pd.notna(x)
    ]
    mejor_base = max(bases) if bases else float("nan")
    # Un IC que no supera el mejor acierto base no es evidencia de ventaja.
    if pd.isna(mejor_base) or fila.ic95_inferior <= mejor_base:
        return (
            "El LightGBM no demuestra una mejora estadísticamente clara sobre las líneas base con su "
            "IC de Wilson; no debe presentarse como ventaja."
        )
    return (
        "El límite inferior del IC de Wilson del LightGBM supera la mejor línea base observada; "
        "aun así el resultado requiere seguimiento fuera de muestra."
    )


def escribir_informe(
    ruta: Path,
    resumenes: dict[tuple[str, str], pd.DataFrame],
    duracion: float,
    nota_ejecucion: str | None = None,
    selecciones: dict[str, dict[str, object]] | None = None,
) -> None:
    """Escribe una nota Obsidian honesta a partir de métricas ya calculadas."""
    secciones: list[str] = [
        "---",
        "tags: [modelo, backtest]",
        "estado: generado",
        f"fecha: {date.today().isoformat()}",
        "---",
        "",
        "# Backtest walk-forward",
        "",
        "> Volver a [[Inicio]] · Contexto: [[arquitectura]] · [[decisiones]]",
        "",
        "Las métricas se calculan solo en días con señal (probabilidad fuera de 0.45–0.55); "
        "las líneas base se evalúan en exactamente esos mismos días.",
    ]
    if nota_ejecucion:
        secciones.extend(["", f"> {nota_ejecucion}"])
    for momento, titulo_momento in (
        ("nocturna", "Nocturna (16:30 ET)"),
        ("premarket", "Premarket (08:45 ET)"),
    ):
        secciones.extend(["", f"## {titulo_momento}"])
        for objetivo, titulo_objetivo in (("voo", "VOO"), ("es_proxy", "ES (proxy SPY)")):
            datos = resumenes.get((momento, objetivo), pd.DataFrame())
            secciones.extend(
                ["", f"### {titulo_objetivo}", "", _tabla(datos), "", f"Conclusión: {_conclusion(datos)}"]
            )
    secciones.extend(["", "## Qué usa la app", ""])
    if selecciones:
        secciones.extend(
            [
                "La selección exige que el modelo supere a la mejor línea base en los mismos días con señal "
                "y que el límite inferior del IC 95 % de Wilson también la supere.",
                "",
                "| Objetivo y momento | Elección | Evidencia |",
                "|---|---|---|",
            ]
        )
        for clave, seleccion in selecciones.items():
            if not seleccion:
                secciones.append(f"| {clave} | Sin decisión | No hubo días comparables. |")
                continue
            evidencia = (
                f"modelo {_porcentaje(seleccion['acierto_modelo'])}; "
                f"base {_porcentaje(seleccion['acierto_linea_base'])}; "
                f"IC inferior {_porcentaje(seleccion['ic95_inferior_modelo'])}."
            )
            secciones.append(f"| {clave} | {seleccion['elegido']} | {evidencia} |")
    else:
        secciones.append("Se generará al ejecutar el CLI del backtest.")
    secciones.extend(
        [
            "",
            "## Limitaciones",
            "",
            "- ES usa SPY como proxy histórico (ADR-011), no precios ES exactos de 09:30/16:00.",
            "- El tramo premarket solo puede cubrir aproximadamente dos años desde el histórico "
            "horario disponible.",
            "- Noticias y calendario económico no entran: no tienen historia suficiente para un "
            "backtest comparable.",
            "- FRED se retrasa dos días hábiles de forma conservadora, aunque algunas "
            "publicaciones reales llegan antes.",
            "- `es_overnight` usa el precio de apertura de la barra horaria de las 08:00 ET (conocido a las "
            "08:00) frente al de las 16:00 ET del día de mercado anterior.",
            "",
            f"Generado automáticamente en {duracion:.2f} s por `apertura.modelo.reporte`.",
        ]
    )
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("\n".join(secciones) + "\n", encoding="utf-8")
