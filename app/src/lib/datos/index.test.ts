import { vi } from "vitest"

const cliente = vi.hoisted(() => ({ from: vi.fn() }))

vi.mock("@supabase/supabase-js", () => ({
  createClient: vi.fn(() => cliente),
}))

import { crearFuenteDatos, datosEjemplo, datosSupabase } from "."

describe("selección de fuente de datos", () => {
  beforeEach(() => vi.clearAllMocks())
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

  it("usa el acierto del modelo de la predicción premarket", async () => {
    const consulta = (data: unknown) => {
      const cadena = {
        select: vi.fn(),
        eq: vi.fn(),
        order: vi.fn(),
        limit: vi.fn(),
        maybeSingle: vi.fn().mockResolvedValue({ data, error: null }),
      }
      cadena.select.mockReturnValue(cadena)
      cadena.eq.mockReturnValue(cadena)
      cadena.order.mockReturnValue(cadena)
      cadena.limit.mockReturnValue(cadena)
      return cadena
    }
    const consultaPremarket = consulta({
      id: 1,
      fecha_objetivo: "2026-12-14",
      momento: "premarket",
      modelo: { acierto_backtest: 0.87 },
      serie: { codigo: "VOO" },
    })
    const consultaNocturna = consulta({
      id: 2,
      fecha_objetivo: "2026-12-15",
      momento: "nocturna",
      modelo: { acierto_backtest: 0.56 },
      serie: { codigo: "VOO" },
    })
    cliente.from.mockReturnValueOnce(consultaPremarket).mockReturnValueOnce(consultaNocturna)

    const datos = await datosSupabase("https://ejemplo.supabase.co", "clave").hoy("VOO")

    expect(datos.aciertoHistorico).toBe(0.87)
    expect(consultaPremarket.select).toHaveBeenCalledWith(
      "*, serie:serie_id(codigo), modelo:modelo_id(acierto_backtest)",
    )

    cliente.from.mockReset()
    cliente.from.mockReturnValueOnce(consulta(null)).mockReturnValueOnce(consultaNocturna)
    await expect(
      datosSupabase("https://ejemplo.supabase.co", "clave").hoy("VOO"),
    ).resolves.toMatchObject({
      aciertoHistorico: 0.56,
    })

    cliente.from.mockReset()
    cliente.from.mockReturnValue(consulta(null))
    await expect(
      datosSupabase("https://ejemplo.supabase.co", "clave").hoy("VOO"),
    ).resolves.toMatchObject({
      aciertoHistorico: 0,
    })
  })
})
