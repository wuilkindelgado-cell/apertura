import type { Activo, Prediccion, RangoDia } from "@/lib/datos"
import type { InclinacionAnimo } from "@/lib/datos/animo"

const moneda = new Intl.NumberFormat("es-PE", {
  style: "currency",
  currency: "USD",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})
const porcentaje = new Intl.NumberFormat("es-PE", {
  minimumFractionDigits: 0,
  maximumFractionDigits: 1,
})

export interface DatosResumenDelDia {
  activo: Activo
  prediccion: Prediccion
  estadoSenal: "al-dia" | "pendiente" | "faltante"
  rango?: RangoDia
  cierreAnterior?: number
  animo?: InclinacionAnimo
}

/** Frases breves para entender el día sin tener que interpretar porcentajes ni gráficos. */
export function resumenDelDia({
  activo,
  prediccion,
  estadoSenal,
  rango,
  cierreAnterior,
  animo,
}: DatosResumenDelDia): string[] {
  const nombre = activo === "VOO" ? "VOO" : "Los futuros del S&P 500"
  const frases: string[] = []
  if (estadoSenal !== "al-dia") {
    frases.push("Aún no hay señal de hoy.")
  } else if (prediccion.direccion === "neutral") {
    frases.push(`${nombre}: aún no hay una señal clara.`)
  } else {
    const direccion = prediccion.direccion === "alza" ? "arriba" : "abajo"
    const signo = prediccion.variacionEsperadaPct > 0 ? "+" : ""
    frases.push(
      `${nombre} probablemente abra ${direccion} (${signo}${porcentaje.format(prediccion.variacionEsperadaPct)} %).`,
    )
  }

  if (rango) {
    const bajo =
      cierreAnterior !== undefined
        ? cierreAnterior * (1 + prediccion.rangoBajoPct / 100)
        : rango.precioBajo
    const alto =
      cierreAnterior !== undefined
        ? cierreAnterior * (1 + prediccion.rangoAltoPct / 100)
        : rango.precioAlto
    frases.push(
      `Hoy se movería entre ${moneda.format(bajo)} y ${moneda.format(alto)}. Para comprar más barato: ${moneda.format(rango.precioCompra)}.`,
    )
  }

  if (animo === "alza") frases.push("Noticias: mayormente positivas.")
  if (animo === "baja") frases.push("Noticias: mayormente negativas.")
  if (animo === "mixto") frases.push("Noticias: mixtas.")
  return frases
}
