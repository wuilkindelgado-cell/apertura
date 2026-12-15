import { vi } from "vitest"

const cliente = vi.hoisted(() => ({ from: vi.fn() }))

vi.mock("@supabase/supabase-js", () => ({
  createClient: vi.fn(() => cliente),
}))

import { armarMercados, crearFuenteDatos, datosEjemplo, datosSupabase } from "."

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
        in: vi.fn(),
        order: vi.fn(),
        limit: vi.fn(),
        maybeSingle: vi.fn().mockResolvedValue({ data, error: null }),
      }
      cadena.select.mockReturnValue(cadena)
      cadena.eq.mockReturnValue(cadena)
      cadena.in.mockReturnValue(cadena)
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
    cliente.from
      .mockReturnValueOnce(consultaPremarket)
      .mockReturnValueOnce(consultaNocturna)
      .mockReturnValue(consulta(null))

    const datos = await datosSupabase("https://ejemplo.supabase.co", "clave").hoy("VOO")

    expect(datos.aciertoHistorico).toBe(0.87)
    expect(consultaPremarket.select).toHaveBeenCalledWith(
      "*, serie:serie_id!inner(codigo), modelo:modelo_id(acierto_backtest)",
    )

    cliente.from.mockReset()
    cliente.from
      .mockReturnValueOnce(consulta(null))
      .mockReturnValueOnce(consultaNocturna)
      .mockReturnValue(consulta(null))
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

describe("mercados globales de Hoy", () => {
  it("calcula la variación con los dos últimos cierres y el bono en puntos", () => {
    const mercados = armarMercados(
      [
        { codigo: "^N225", cierre: 39214 },
        { codigo: "^N225", cierre: 38937 },
        { codigo: "^GDAXI", cierre: 20508 },
        { codigo: "^GDAXI", cierre: 20508 },
      ],
      [4.18, 4.2],
    )
    expect(mercados.map((m) => m.nombre)).toEqual(["Nikkei 225", "DAX", "Rend. Tesoro 10a"])
    // 39214 / 38937 - 1 = 0,7114 %
    expect(mercados[0].valor).toBe("39,214")
    expect(mercados[0].variacion).toBeCloseTo(0.7114, 3)
    expect(mercados[1].variacion).toBe(0)
    expect(mercados[2]).toMatchObject({ valor: "4.18 %" })
    expect(mercados[2].variacion).toBeCloseTo(-0.02, 10)
  })

  it("para los futuros ES usa la captura horaria y la variación de la premarket", () => {
    const [es] = armarMercados([{ codigo: "ES=F", cierre: 6000 }], [], {
      precio: 6120.25,
      variacionPct: 1.16,
    })
    expect(es).toEqual({ nombre: "Futuros ES", valor: "6,120.25", variacion: 1.16 })
  })

  it("omite los mercados sin datos", () => {
    expect(armarMercados([], [])).toEqual([])
  })
})
