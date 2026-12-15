import { describe, expect, it } from "vitest"

import { textoAlerta } from "./alertas"

describe("textoAlerta", () => {
  it("describe cada tipo de alerta en español", () => {
    expect(textoAlerta({ tipo: "bajo", umbral: 600 })).toBe("Si VOO baja a $600,00")
    expect(textoAlerta({ tipo: "alto", umbral: 660 })).toBe("Si VOO sube a $660,00")
    expect(textoAlerta({ tipo: "compra", umbral: null })).toBe(
      "Si llega al precio para comprar barato (cada día)",
    )
    expect(textoAlerta({ tipo: "movimiento", umbral: 2 })).toBe("Si se mueve más de 2 % en el día")
  })
})
