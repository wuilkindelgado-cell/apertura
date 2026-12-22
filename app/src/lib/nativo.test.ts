import { describe, expect, it, vi } from "vitest"
import { buscarVersionNueva, numeroVersion } from "./nativo"

const respuesta = (cuerpo: unknown, ok = true) =>
  vi.fn().mockResolvedValue({ ok, json: async () => cuerpo }) as unknown as typeof fetch

describe("versiones de la APK", () => {
  it("compara por número y no por texto", () => {
    expect(numeroVersion("1.9")! < numeroVersion("app-v1.10")!).toBe(true)
    expect(numeroVersion("dev")).toBeUndefined()
  })

  it("avisa solo si la publicada es más nueva", async () => {
    expect(await buscarVersionNueva("1.9", respuesta({ tag_name: "app-v1.10" }))).toBe("1.10")
    expect(await buscarVersionNueva("1.10", respuesta({ tag_name: "app-v1.10" }))).toBeUndefined()
    expect(await buscarVersionNueva("dev", respuesta({ tag_name: "app-v1.10" }))).toBeUndefined()
  })

  it("sin conexión o con error de GitHub no molesta", async () => {
    expect(await buscarVersionNueva("1.1", respuesta({}, false))).toBeUndefined()
    const falla = vi.fn().mockRejectedValue(new Error("sin red")) as unknown as typeof fetch
    expect(await buscarVersionNueva("1.1", falla)).toBeUndefined()
  })
})
