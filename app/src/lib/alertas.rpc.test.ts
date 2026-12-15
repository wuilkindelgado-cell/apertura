import { beforeEach, describe, expect, it, vi } from "vitest"

const rpc = vi.hoisted(() => vi.fn())

vi.mock("@/lib/datos", () => ({ clienteSupabase: { rpc } }))

import { borrarAlerta, guardarAlerta, listarAlertas } from "./alertas"

describe("RPC de alertas de precio", () => {
  beforeEach(() => {
    rpc.mockReset()
    Object.defineProperty(navigator, "serviceWorker", {
      configurable: true,
      value: {
        ready: Promise.resolve({
          pushManager: {
            getSubscription: vi.fn().mockResolvedValue({ endpoint: "https://push.prueba/uno" }),
          },
        }),
      },
    })
  })

  it("lista, guarda y borra solo usando el endpoint de la suscripción", async () => {
    rpc
      .mockResolvedValueOnce({
        data: [{ id: 1, tipo: "bajo", umbral: 600, activa: true }],
        error: null,
      })
      .mockResolvedValueOnce({ data: 2, error: null })
      .mockResolvedValueOnce({ error: null })

    await expect(listarAlertas()).resolves.toHaveLength(1)
    await expect(guardarAlerta("bajo", 600)).resolves.toBe(2)
    await expect(borrarAlerta(2)).resolves.toBeUndefined()
    expect(rpc).toHaveBeenNthCalledWith(1, "listar_alertas", {
      p_endpoint: "https://push.prueba/uno",
    })
    expect(rpc).toHaveBeenNthCalledWith(2, "guardar_alerta", {
      p_endpoint: "https://push.prueba/uno",
      p_tipo: "bajo",
      p_umbral: 600,
    })
    expect(rpc).toHaveBeenNthCalledWith(3, "borrar_alerta", {
      p_endpoint: "https://push.prueba/uno",
      p_id: 2,
    })
  })

  it("exige avisos activos y un umbral positivo", async () => {
    await expect(guardarAlerta("alto", 0)).rejects.toThrow("mayor que cero")
    Object.defineProperty(navigator, "serviceWorker", { configurable: true, value: undefined })
    await expect(listarAlertas()).rejects.toThrow("Activa los avisos primero")
  })
})
