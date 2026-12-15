import { describe, expect, it } from "vitest"
import { resumenDelDia } from "./resumen"

const prediccion = {
  id: 1,
  activo: "VOO" as const,
  fecha: "2026-12-15",
  momento: "premarket" as const,
  probAlza: 0.6,
  direccion: "alza" as const,
  confianza: "media" as const,
  variacionEsperadaPct: 0.7,
  rangoBajoPct: -0.08,
  rangoAltoPct: 1.42,
  explicacion: "",
}

describe("resumenDelDia", () => {
  it("convierte la señal y el rango a frases simples en dólares", () => {
    expect(
      resumenDelDia({
        activo: "VOO",
        prediccion,
        estadoSenal: "al-dia",
        cierreAnterior: 641.02,
        rango: {
          fecha: "2026-12-15",
          momento: "premarket",
          precioReferencia: 641.02,
          rangoEsperadoPct: 1,
          caidaP20Pct: -1,
          subidaP80Pct: 1,
          precioCompra: 635,
          precioBajo: 635,
          precioAlto: 650,
          multiplicadorEvento: 1,
        },
        animo: "baja",
      }),
    ).toEqual([
      "VOO probablemente abra arriba (+0.7 %).",
      "Hoy se movería entre USD 640.51 y USD 650.12. Para comprar más barato: USD 635.00.",
      "Noticias: mayormente negativas.",
    ])
  })

  it("deja claro cuando todavía no existe una señal vigente", () => {
    expect(resumenDelDia({ activo: "VOO", prediccion, estadoSenal: "pendiente" })).toEqual([
      "Aún no hay señal de hoy.",
    ])
  })
})
