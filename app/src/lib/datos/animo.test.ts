import { describe, expect, it } from "vitest"
import type { NoticiaDatos } from "."
import { animoDelDia } from "./animo"

const ahora = new Date("2026-12-15T18:00:00Z").getTime()

function noticia(
  id: number,
  impacto: NonNullable<NoticiaDatos["impacto"]>,
  importancia: 1 | 2 | 3 = 1,
  horasAntes = 1,
): NoticiaDatos {
  return {
    id,
    titulo: "Noticia",
    url: "#",
    fuente: "Fuente",
    publicadaEn: new Date(ahora - horasAntes * 60 * 60_000).toISOString(),
    impacto,
    importancia,
  }
}

describe("animoDelDia", () => {
  it("devuelve sin datos cuando no hay noticias con impacto", () => {
    expect(animoDelDia([], ahora)).toMatchObject({
      positivas: 0,
      negativas: 0,
      inciertas: 0,
      total: 0,
      puntaje: 0,
      inclinacion: "sin-datos",
    })
  })

  it("inclina al alza cuando todas las noticias son positivas", () => {
    expect(animoDelDia([noticia(1, "sube", 3), noticia(2, "sube", 1)], ahora)).toMatchObject({
      positivas: 2,
      total: 2,
      puntaje: 1,
      inclinacion: "alza",
    })
  })

  it("usa la ponderación y conserva una mezcla sin dirección clara", () => {
    const resultado = animoDelDia(
      [noticia(1, "sube", 3), noticia(2, "baja", 3), noticia(3, "neutral", 1)],
      ahora,
    )
    expect(resultado).toMatchObject({
      positivas: 1,
      negativas: 1,
      inciertas: 1,
      total: 3,
      puntaje: 0,
      inclinacion: "mixto",
    })
  })

  it("ignora las noticias de hace más de 24 horas", () => {
    expect(animoDelDia([noticia(1, "baja", 3, 25), noticia(2, "sube", 1, 2)], ahora)).toMatchObject(
      {
        positivas: 1,
        negativas: 0,
        total: 1,
        inclinacion: "alza",
      },
    )
  })
})
