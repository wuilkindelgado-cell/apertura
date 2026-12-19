import { vi } from "vitest"

const cliente = vi.hoisted(() => ({ from: vi.fn() }))

vi.mock("@supabase/supabase-js", () => ({
  createClient: vi.fn(() => cliente),
}))

import { armarMercados, crearFuenteDatos, datosEjemplo, datosSupabase, resumirHistorial } from "."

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

  it("incluye el rango de VOO en los datos de Hoy", async () => {
    const hoy = await datosEjemplo.hoy("VOO")
    expect(hoy.rango).toMatchObject({
      momento: "premarket",
      precioCompra: expect.any(Number),
      precioBajo: expect.any(Number),
      precioAlto: expect.any(Number),
    })
    expect(hoy.rango?.precioCompra).toBeLessThan(hoy.rango?.precioReferencia ?? 0)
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

  it("mapea las noticias publicadas recientemente", async () => {
    const consulta = {
      select: vi.fn(),
      gte: vi.fn(),
      order: vi.fn(),
      limit: vi.fn().mockResolvedValue({
        data: [
          {
            id: 9,
            titulo: "Original headline",
            resumen_es: "Resumen simple",
            url: "https://ejemplo.com/noticia",
            publicada_en: "2026-12-14T15:00:00Z",
            categoria: "macro",
            impacto: "sube",
            importancia: 3,
            analisis: "Puede impulsar el mercado.",
            fuente: { nombre: "Reuters" },
          },
        ],
        error: null,
      }),
    }
    consulta.select.mockReturnValue(consulta)
    consulta.gte.mockReturnValue(consulta)
    consulta.order.mockReturnValue(consulta)
    cliente.from.mockReturnValue(consulta)

    await expect(datosSupabase("https://ejemplo.supabase.co", "clave").noticias()).resolves.toEqual(
      [
        {
          id: 9,
          titulo: "Original headline",
          resumen: "Resumen simple",
          url: "https://ejemplo.com/noticia",
          publicadaEn: "2026-12-14T15:00:00Z",
          categoria: "macro",
          impacto: "sube",
          importancia: 3,
          analisis: "Puede impulsar el mercado.",
          fuente: "Reuters",
        },
      ],
    )
    expect(consulta.select).toHaveBeenCalledWith(
      "id, titulo, url, publicada_en, categoria, resumen_es, impacto, importancia, analisis, fuente:fuente_id(nombre)",
    )
    expect(consulta.gte).toHaveBeenCalledWith("publicada_en", expect.any(String))
    expect(consulta.order).toHaveBeenCalledWith("publicada_en", { ascending: false })
    expect(consulta.limit).toHaveBeenCalledWith(60)
  })

  it("usa el acierto del modelo de la predicción premarket", async () => {
    const consulta = (data: unknown) => {
      const cadena = {
        select: vi.fn(),
        eq: vi.fn(),
        lt: vi.fn(),
        in: vi.fn(),
        order: vi.fn(),
        limit: vi.fn(),
        maybeSingle: vi.fn().mockResolvedValue({ data, error: null }),
      }
      cadena.select.mockReturnValue(cadena)
      cadena.eq.mockReturnValue(cadena)
      cadena.lt.mockReturnValue(cadena)
      cadena.in.mockReturnValue(cadena)
      cadena.order.mockReturnValue(cadena)
      cadena.limit.mockReturnValue(cadena)
      return cadena
    }
    const consultaPremarket = consulta({
      id: 1,
      fecha_objetivo: "2026-12-14",
      momento: "premarket",
      generada_en: "2026-12-14T14:17:00Z",
      modelo: { acierto_backtest: 0.87 },
      serie: { codigo: "VOO" },
    })
    const consultaNocturna = consulta({
      id: 2,
      fecha_objetivo: "2026-12-14",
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
    expect(datos.premarket.generadaEn).toBe("2026-12-14T14:17:00Z")
    // La tabla nueva puede no existir aún: esa consulta no debe impedir cargar Hoy.
    expect(datos.cierre).toBeUndefined()
    expect(datos.ultimaSesion).toBeUndefined()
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

    // Terminada la sesión, manda la fila nocturna del día siguiente.
    cliente.from.mockReset()
    cliente.from
      .mockReturnValueOnce(consultaPremarket)
      .mockReturnValueOnce(
        consulta({
          id: 3,
          fecha_objetivo: "2026-12-15",
          momento: "nocturna",
          direccion: "neutral",
        }),
      )
      .mockReturnValue(consulta(null))
    await expect(
      datosSupabase("https://ejemplo.supabase.co", "clave").hoy("VOO"),
    ).resolves.toMatchObject({ premarket: { fecha: "2026-12-15", momento: "nocturna" } })

    cliente.from.mockReset()
    cliente.from.mockReturnValue(consulta(null))
    await expect(
      datosSupabase("https://ejemplo.supabase.co", "clave").hoy("VOO"),
    ).resolves.toMatchObject({
      aciertoHistorico: 0,
    })
  })

  it("conserva el siguiente anuncio importante que queda fuera del periodo", async () => {
    const cadena = (data: unknown) => {
      const consulta = {
        select: vi.fn(),
        gte: vi.fn(),
        lte: vi.fn(),
        gt: vi.fn(),
        order: vi.fn(),
        limit: vi.fn().mockResolvedValue({ data, error: null }),
      }
      consulta.select.mockReturnValue(consulta)
      consulta.gte.mockReturnValue(consulta)
      consulta.lte.mockReturnValue(consulta)
      consulta.gt.mockReturnValue(consulta)
      consulta.order.mockReturnValue(consulta)
      return consulta
    }
    const periodo = cadena([])
    const siguiente = cadena([
      {
        id: 3,
        fecha_hora: "2026-12-25T15:00:00Z",
        nombre: "Decisión de tasas",
        tipo: "fed",
        importancia: 3,
      },
    ])
    cliente.from.mockReturnValueOnce(periodo).mockReturnValueOnce(siguiente)

    await expect(
      datosSupabase("https://ejemplo.supabase.co", "clave").calendario("hoy"),
    ).resolves.toEqual([
      {
        id: 3,
        fechaHora: "2026-12-25T15:00:00Z",
        nombre: "Decisión de tasas",
        tipo: "fed",
        importancia: 3,
        previsto: undefined,
        real: undefined,
        fueraDelPeriodo: true,
      },
    ])
    expect(siguiente.gt).toHaveBeenCalledWith("fecha_hora", expect.any(String))
    expect(siguiente.limit).toHaveBeenCalledWith(1)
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

describe("resumen del historial", () => {
  const dia = (acerto: boolean, dentro_rango: boolean, i: number) => ({
    fecha: `2026-11-${String(30 - i).padStart(2, "0")}`,
    direccion: "alza",
    variacion_pct: 0.1,
    acerto,
    dentro_rango,
  })
  it("calcula cada ventana con sus propios días", () => {
    // 7 aciertos recientes y luego 3 fallos: 7 días = 100 %, total = 70 %.
    const filas = [
      ...Array.from({ length: 7 }, (_, i) => dia(true, true, i)),
      ...Array.from({ length: 3 }, (_, i) => dia(false, false, i + 7)),
    ]
    const r = resumirHistorial(filas, 0.85, 0.56)
    expect(r.metricas.map((m) => m.acierto)).toEqual([1, 0.7, 0.7])
    expect(r.metricas[2].rango).toBeCloseTo(0.7)
    expect(r.metricas.map((m) => m.dias)).toEqual([7, 10, 10])
    expect(r.lineasBase.map((b) => b.acierto)).toEqual([0.85, 0.56])
  })
  it("sin datos devuelve ceros y oculta líneas base desconocidas", () => {
    const r = resumirHistorial([], 0, 0)
    expect(r.metricas.every((m) => m.acierto === 0)).toBe(true)
    expect(r.lineasBase).toEqual([])
    expect(r.dias).toEqual([])
  })
})
