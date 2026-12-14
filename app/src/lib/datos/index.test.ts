import { vi } from "vitest"

const cliente = vi.hoisted(() => ({ from: vi.fn() }))

vi.mock("@supabase/supabase-js", () => ({
  createClient: vi.fn(() => cliente),
}))

import { crearFuenteDatos, datosEjemplo, datosSupabase } from "."

describe("selección de fuente de datos", () => {
  it("usa datos de ejemplo sin variables de Supabase", () => {
    expect(crearFuenteDatos({})).toBe(datosEjemplo)
  })
  it("crea la fuente Supabase cuando existen ambas variables", () => {
    expect(
      crearFuenteDatos({
        VITE_SUPABASE_URL: "https://ejemplo.supabase.co",
        VITE_SUPABASE_PUBLISHABLE_KEY: "clave-publica",
      }),
    ).not.toBe(datosEjemplo)
  })
  it("cambiar de VOO a ES cambia los datos", async () => {
    const voo = await datosEjemplo.hoy("VOO")
    const es = await datosEjemplo.hoy("ES=F")
    expect(voo.activo).toBe("VOO")
    expect(es.activo).toBe("ES=F")
    expect(voo.premarket.id).not.toBe(es.premarket.id)
  })

  it("devuelve la cartera inicial si aún no existe una cartera", async () => {
    const consulta = {
      select: vi.fn(),
      eq: vi.fn(),
      limit: vi.fn(),
      maybeSingle: vi.fn().mockResolvedValue({ data: null, error: null }),
    }
    consulta.select.mockReturnValue(consulta)
    consulta.eq.mockReturnValue(consulta)
    consulta.limit.mockReturnValue(consulta)
    cliente.from.mockReturnValue(consulta)

    await expect(
      datosSupabase("https://ejemplo.supabase.co", "clave").simulacion("VOO"),
    ).resolves.toEqual({
      capitalInicial: 10000,
      valorActual: 10000,
      evolucion: [],
      operaciones: [],
    })
    expect(consulta.select).toHaveBeenCalledWith(
      expect.stringContaining("serie:serie_id!inner(codigo)"),
    )
  })
})
