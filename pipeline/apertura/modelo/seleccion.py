"""Regla conservadora para decidir qué predicción publica la aplicación."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import pandas as pd

from apertura.modelo.backtest import intervalo_wilson


@dataclass(frozen=True)
class Seleccion:
    """Resultado auditable de comparar un modelo con sus líneas base."""

    elegido: str
    modelo: str
    linea_base: str
    dias: int
    acierto_modelo: float
    acierto_linea_base: float
    ic95_inferior_modelo: float
    ic95_superior_modelo: float
    supera_linea_base: bool
    ic_supera_linea_base: bool

    def como_dict(self) -> dict[str, object]:
        return asdict(self)


def elegir_entre_modelo_y_lineas_base(
    modelo: str,
    aciertos_modelo: int,
    total: int,
    aciertos_lineas_base: dict[str, int],
) -> Seleccion:
    """Elige modelo solo con mejora y límite Wilson superior a la mejor base.

    Los aciertos deben provenir exactamente de los mismos días con señal.
    """
    if total <= 0 or not aciertos_lineas_base:
        raise ValueError("Se necesitan días y al menos una línea base para seleccionar")
    linea_base, aciertos_base = max(aciertos_lineas_base.items(), key=lambda elemento: elemento[1])
    acierto_modelo = aciertos_modelo / total
    acierto_base = aciertos_base / total
    inferior, superior = intervalo_wilson(aciertos_modelo, total)
    supera = acierto_modelo > acierto_base
    ic_supera = inferior > acierto_base
    return Seleccion(
        elegido=modelo if supera and ic_supera else linea_base,
        modelo=modelo,
        linea_base=linea_base,
        dias=total,
        acierto_modelo=acierto_modelo,
        acierto_linea_base=acierto_base,
        ic95_inferior_modelo=inferior,
        ic95_superior_modelo=superior,
        supera_linea_base=supera,
        ic_supera_linea_base=ic_supera,
    )


def seleccionar_produccion(predicciones: pd.DataFrame) -> dict[str, dict[str, object]]:
    """Evalúa cada modelo en sus mismos días con señal y devuelve el ganador.

    Si ningún modelo pasa la regla, se conserva la mejor línea base del
    candidato con mayor acierto; así nunca se publica una ventaja no demostrada.
    """
    trabajo = predicciones.copy()
    trabajo["senal"] = (trabajo["prob_alza"] < 0.45) | (trabajo["prob_alza"] > 0.55)
    trabajo["prediccion"] = (trabajo["prob_alza"] > 0.55).astype(int)
    candidatas: list[Seleccion] = []
    for modelo, grupo in trabajo.groupby("modelo"):
        con_senal = grupo.loc[grupo["senal"]].copy()
        bases: dict[str, int] = {}
        for base in ("siempre_alza", "ayer", "futuros"):
            columna = f"baseline_{base}"
            disponibles = con_senal.dropna(subset=[columna])
            # La comparación requiere una muestra común para todas las bases.
            if len(disponibles) == len(con_senal) and len(disponibles):
                bases[f"baseline_{base}"] = int((disponibles[columna].astype(int) == disponibles["y"]).sum())
        if not bases:
            continue
        candidatas.append(
            elegir_entre_modelo_y_lineas_base(
                str(modelo), int((con_senal["prediccion"] == con_senal["y"]).sum()), len(con_senal), bases
            )
        )
    if not candidatas:
        return {}
    aprobadas = [candidata for candidata in candidatas if candidata.elegido == candidata.modelo]
    ganadora = max(aprobadas or candidatas, key=lambda candidata: candidata.acierto_modelo)
    if not aprobadas:
        # La opción publicada es la base, aunque el registro conserva la evidencia
        # del modelo más competitivo para que la decisión sea reproducible.
        ganadora = Seleccion(
            elegido=ganadora.linea_base,
            modelo=ganadora.modelo,
            linea_base=ganadora.linea_base,
            dias=ganadora.dias,
            acierto_modelo=ganadora.acierto_modelo,
            acierto_linea_base=ganadora.acierto_linea_base,
            ic95_inferior_modelo=ganadora.ic95_inferior_modelo,
            ic95_superior_modelo=ganadora.ic95_superior_modelo,
            supera_linea_base=ganadora.supera_linea_base,
            ic_supera_linea_base=ganadora.ic_supera_linea_base,
        )
    return ganadora.como_dict()
