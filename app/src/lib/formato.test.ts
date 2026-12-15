import { describe, expect, it } from "vitest"
import { estadoSenal } from "./formato"

describe("estadoSenal", () => {
  it("la señal de hoy está al día", () => {
    expect(estadoSenal("2026-12-15", new Date("2026-12-15T15:00:00Z"))).toBe("al-dia")
  })
  it("antes de las 9:00 de Nueva York la de hoy está pendiente", () => {
    expect(estadoSenal("2026-12-14", new Date("2026-12-15T13:30:00Z"))).toBe("pendiente")
  })
  it("después de las 9:00 de Nueva York sin señal de hoy es un faltante", () => {
    expect(estadoSenal("2026-12-14", new Date("2026-12-15T14:40:00Z"))).toBe("faltante")
  })
  it("el fin de semana la del viernes está al día", () => {
    expect(estadoSenal("2026-12-18", new Date("2026-12-19T16:00:00Z"))).toBe("al-dia")
  })
})
