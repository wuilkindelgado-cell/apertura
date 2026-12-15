import { afterEach, describe, expect, it, vi } from "vitest"
import { esIOSSinInstalar, estadoAvisos, soportaPush } from "./avisos"

describe("avisos", () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    Object.defineProperty(navigator, "userAgent", { configurable: true, value: "jsdom" })
  })

  it("detecta cuando el navegador no puede recibir avisos", async () => {
    vi.stubGlobal("PushManager", undefined)
    vi.stubGlobal("Notification", undefined)
    expect(soportaPush()).toBe(false)
    await expect(estadoAvisos()).resolves.toBe("no-soportado")
  })

  it("pide instalar Apertura cuando se abre en Safari de iPhone", () => {
    Object.defineProperty(navigator, "userAgent", {
      configurable: true,
      value: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)",
    })
    vi.stubGlobal(
      "matchMedia",
      vi.fn(() => ({ matches: false })),
    )
    expect(esIOSSinInstalar()).toBe(true)
  })

  it("en iPhone sin instalar explica cómo instalar aunque falte el soporte de avisos", async () => {
    // Safari de iPhone no ofrece PushManager hasta que la app se agrega a inicio.
    Object.defineProperty(navigator, "userAgent", {
      configurable: true,
      value: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)",
    })
    vi.stubGlobal(
      "matchMedia",
      vi.fn(() => ({ matches: false })),
    )
    await expect(estadoAvisos()).resolves.toBe("ios-sin-instalar")
  })
})
