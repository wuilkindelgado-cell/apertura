import type { NoticiaDatos } from "."

export type InclinacionAnimo = "alza" | "baja" | "mixto" | "sin-datos"

export interface AnimoDelDia {
  positivas: number
  negativas: number
  inciertas: number
  total: number
  puntaje: number
  inclinacion: InclinacionAnimo
}

/** Resume el peso de las noticias publicadas durante las últimas 24 horas. */
export function animoDelDia(noticias: NoticiaDatos[], ahora: number): AnimoDelDia {
  const desde = ahora - 24 * 60 * 60_000
  const delDia = noticias.filter((noticia) => {
    const publicadaEn = new Date(noticia.publicadaEn).getTime()
    return noticia.impacto !== undefined && publicadaEn >= desde && publicadaEn <= ahora
  })
  const conteo = delDia.reduce(
    (acumulado, noticia) => {
      if (noticia.impacto === "sube") acumulado.positivas += 1
      if (noticia.impacto === "baja") acumulado.negativas += 1
      if (noticia.impacto === "neutral") acumulado.inciertas += 1
      return acumulado
    },
    { positivas: 0, negativas: 0, inciertas: 0 },
  )
  const ponderacion = delDia.reduce(
    (acumulado, noticia) => {
      const peso = noticia.importancia ?? 1
      const signo = noticia.impacto === "sube" ? 1 : noticia.impacto === "baja" ? -1 : 0
      return { suma: acumulado.suma + peso * signo, pesos: acumulado.pesos + peso }
    },
    { suma: 0, pesos: 0 },
  )
  const total = delDia.length
  const puntaje = total === 0 ? 0 : ponderacion.suma / ponderacion.pesos
  const inclinacion: InclinacionAnimo =
    total === 0 ? "sin-datos" : puntaje >= 0.2 ? "alza" : puntaje <= -0.2 ? "baja" : "mixto"

  return { ...conteo, total, puntaje, inclinacion }
}
