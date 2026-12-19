import { beforeEach, describe, expect, it, vi } from "vitest"
import { guardarEnCache, leerDeCache, vaciarCache } from "./cache"

describe("caché de pantallas", () => {
  beforeEach(() => vaciarCache())

  it("marca como antiguos los datos de más de 5 minutos y descarta los de más de un día", () => {
    guardarEnCache("hoy|VOO", { a: 1 }, 0)
    expect(leerDeCache("hoy|VOO", 60_000)).toMatchObject({ datos: { a: 1 }, antiguo: false })
    expect(leerDeCache("hoy|VOO", 6 * 60_000)?.antiguo).toBe(true)
    expect(leerDeCache("hoy|VOO", 25 * 60 * 60_000)).toBeUndefined()
  })

  it("no confunde pantallas y sigue funcionando si el navegador no deja guardar", () => {
    const guardar = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("lleno")
    })
    guardarEnCache("hoy|VOO", 1)
    expect(leerDeCache("hoy|VOO")?.datos).toBe(1)
    expect(leerDeCache("hoy|ES=F")).toBeUndefined()
    guardar.mockRestore()
  })
})
