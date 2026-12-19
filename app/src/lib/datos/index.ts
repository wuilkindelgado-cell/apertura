import { createClient, type SupabaseClient } from "@supabase/supabase-js"

const urlSupabase = import.meta.env.VITE_SUPABASE_URL
const claveSupabase = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY
/** Cliente compartido por la lectura de datos y los avisos de este dispositivo. */
export const clienteSupabase: SupabaseClient | undefined =
  urlSupabase && claveSupabase ? createClient(urlSupabase, claveSupabase) : undefined

export type Activo = "VOO" | "ES=F"
export type Momento = "nocturna" | "premarket"
export type MomentoCierre = Momento | "sesion"

/** Tipos normalizados de las tablas prediccion, resultado, v_acierto y relacionadas. */
export interface Prediccion {
  id: number
  activo: Activo
  fecha: string
  momento: Momento
  probAlza: number
  direccion: "alza" | "baja" | "neutral"
  confianza: "baja" | "media" | "alta"
  variacionEsperadaPct: number
  rangoBajoPct: number
  rangoAltoPct: number
  explicacion: string
  /** Momento en que el pipeline terminó esta predicción. */
  generadaEn?: string
}

export interface RangoDia {
  fecha: string
  momento: Momento
  precioReferencia: number
  rangoEsperadoPct: number
  caidaP20Pct: number
  subidaP80Pct: number
  precioCompra: number
  precioBajo: number
  precioAlto: number
  evento?: string
  multiplicadorEvento: number
}

export interface PrecioEnVivo {
  precio: number
  capturadoEn: string
  cierreAnterior?: number
  aperturaHoy?: number
}

/** Pronóstico de cómo termina VOO el día frente al cierre anterior. */
export interface PrediccionCierre {
  fecha: string
  momento: MomentoCierre
  generadaEn: string
  cierreAnterior: number
  probAlza: number
  direccion: "alza" | "baja" | "neutral"
  aciertoBacktest: number
  variacionActualPct: number
  variacionEsperadaPct: number
  rangoBajoPct: number
  rangoAltoPct: number
}

/** Lo que pasó en la última sesión terminada, junto a lo que se dijo antes de abrir. */
export interface UltimaSesionDatos {
  fecha: string
  apertura: { realPct: number; direccion: "alza" | "baja" | "neutral"; acerto: boolean | null }
  cierre?: {
    realPct: number
    direccion?: "alza" | "baja" | "neutral"
    acerto: boolean | null
  }
}

export interface HoyDatos {
  activo: Activo
  premarket: Prediccion
  nocturna: Prediccion
  metodo: string
  aciertoHistorico: number
  rango?: RangoDia
  cierreAnterior?: number
  cierre?: { previa?: PrediccionCierre; sesion?: PrediccionCierre }
  ultimaSesion?: UltimaSesionDatos
  enVivo?: PrecioEnVivo
  mercados: Array<{ nombre: string; valor: string; variacion: number }>
}

export interface ExplicacionDatos {
  texto: string
  factores: Array<{ nombre: string; peso: number }>
  noticias: Array<{ titulo: string; fuente: string; url: string }>
}

export interface HistorialDatos {
  metricas: Array<{ etiqueta: string; acierto: number; rango: number; dias?: number }>
  lineasBase: Array<{ nombre: string; acierto: number }>
  dias: Array<{
    fecha: string
    direccion: string
    resultado: string
    acerto: boolean | null
    dentroRango: boolean
  }>
  cierre?: { dias: number; aciertos: number; evaluados: number }
}

export interface EventoEconomico {
  id: number
  fechaHora: string
  nombre: string
  tipo: string
  importancia: number
  previsto?: string
  real?: string
  /** El evento se muestra como referencia, pero queda fuera del periodo elegido. */
  fueraDelPeriodo?: boolean
}

export interface SimulacionDatos {
  capitalInicial: number
  valorActual: number
  evolucion: Array<{ fecha: string; cartera: number; mantener: number }>
  operaciones: Array<{ fecha: string; accion: string; ganancia: number }>
}

export interface AjustesDatos {
  rol: "admin" | "miembro"
  avisos: { noticias: boolean; premarket: boolean; resultado: boolean; nocturna: boolean }
}

export interface NoticiaDatos {
  id: number
  titulo: string
  resumen?: string
  url: string
  fuente: string
  publicadaEn: string
  categoria?: "fed" | "politica" | "macro" | "empresas" | "global"
  impacto?: "sube" | "baja" | "neutral"
  importancia?: 1 | 2 | 3
  analisis?: string
}

export interface EstadoPipeline {
  tareas: Array<{
    tarea: string
    estado: "ok" | "error"
    inicio: string
    registros: number
    error?: string
  }>
  modeloActivo?: {
    version: string
    algoritmo: string
    aciertoBacktest: number
    coberturaRango: number
  }
}

export interface FuenteDatos {
  hoy(activo: Activo): Promise<HoyDatos>
  explicacion(prediccionId: number): Promise<ExplicacionDatos>
  historial(activo: Activo): Promise<HistorialDatos>
  calendario(rango: "hoy" | "semana"): Promise<EventoEconomico[]>
  noticias(): Promise<NoticiaDatos[]>
  simulacion(activo: Activo): Promise<SimulacionDatos>
  ajustes(): Promise<AjustesDatos>
  estadoPipeline(): Promise<EstadoPipeline>
  guardarAjustes?(avisos: AjustesDatos["avisos"]): Promise<void>
}

const fecha = "2026-12-14"
const premarket = (activo: Activo): Prediccion => ({
  id: activo === "VOO" ? 101 : 102,
  activo,
  fecha,
  momento: "premarket",
  probAlza: activo === "VOO" ? 0.62 : 0.64,
  direccion: "alza",
  confianza: "media",
  variacionEsperadaPct: activo === "VOO" ? 0.3 : 0.28,
  rangoBajoPct: 0.1,
  rangoAltoPct: activo === "VOO" ? 0.5 : 0.48,
  generadaEn: "2026-12-14T14:15:00Z",
  explicacion:
    "Los futuros ES suben durante la noche, mientras Europa acompaña el movimiento. Los rendimientos a 10 años suben levemente y moderan la señal.",
})
const nocturna = (activo: Activo): Prediccion => ({
  id: activo === "VOO" ? 91 : 92,
  activo,
  fecha,
  momento: "nocturna",
  probAlza: 0.56,
  direccion: "neutral",
  confianza: "baja",
  variacionEsperadaPct: 0,
  rangoBajoPct: -0.7,
  rangoAltoPct: 0.7,
  generadaEn: "2026-12-14T21:30:00Z",
  explicacion:
    "No hay señal operable al cierre: históricamente la probabilidad de alza nocturna es cercana a 56 %.",
})
const rangoEjemplo: RangoDia = {
  fecha,
  momento: "premarket",
  precioReferencia: 612.4,
  rangoEsperadoPct: 1.32,
  caidaP20Pct: -1.08,
  subidaP80Pct: 0.94,
  precioCompra: 605.79,
  precioBajo: 605.79,
  precioAlto: 618.16,
  evento: "Índice de precios al consumidor (CPI)",
  multiplicadorEvento: 1.1,
}

export const datosEjemplo: FuenteDatos = {
  async hoy(activo) {
    return {
      activo,
      premarket: premarket(activo),
      nocturna: nocturna(activo),
      metodo: "Señal: futuros ES (variación nocturna)",
      aciertoHistorico: 0.85,
      rango: activo === "VOO" ? rangoEjemplo : undefined,
      cierreAnterior: activo === "VOO" ? 609.61 : undefined,
      cierre:
        activo === "VOO"
          ? {
              previa: {
                fecha,
                momento: "premarket",
                generadaEn: "2026-12-14T14:15:00Z",
                cierreAnterior: 609.61,
                probAlza: 0.74,
                direccion: "alza",
                aciertoBacktest: 0.75,
                variacionActualPct: 0.31,
                variacionEsperadaPct: 0.66,
                rangoBajoPct: 0.12,
                rangoAltoPct: 0.94,
              },
              sesion: {
                fecha,
                momento: "sesion",
                generadaEn: new Date(Date.now() - 8 * 60_000).toISOString(),
                cierreAnterior: 609.61,
                probAlza: 0.74,
                direccion: "alza",
                aciertoBacktest: 0.75,
                variacionActualPct: 0.54,
                variacionEsperadaPct: 0.66,
                rangoBajoPct: 0.2,
                rangoAltoPct: 0.98,
              },
            }
          : undefined,
      enVivo:
        activo === "VOO"
          ? {
              precio: 612.9,
              capturadoEn: new Date(Date.now() - 8 * 60_000).toISOString(),
              cierreAnterior: 609.61,
              aperturaHoy: 612.4,
            }
          : undefined,
      ultimaSesion: {
        fecha: "2026-12-11",
        apertura: { realPct: 0.34, direccion: "alza", acerto: true },
        cierre: { realPct: -0.21, direccion: "alza", acerto: false },
      },
      mercados: [
        { nombre: "Futuros ES", valor: "6,120.25", variacion: 0.31 },
        { nombre: "Euro Stoxx 50", valor: "5,154", variacion: 0.22 },
        { nombre: "Nikkei 225", valor: "39,214", variacion: 0.71 },
        { nombre: "DAX", valor: "20,508", variacion: 0.18 },
        { nombre: "Rend. Tesoro 10a", valor: "4.18 %", variacion: -0.02 },
      ],
    }
  },
  async explicacion() {
    return {
      texto:
        "La señal premarket se basa en la variación nocturna de los futuros ES. Asia y Europa acompañan el movimiento. El alza de los rendimientos del Tesoro limita la confianza, por lo que el rango sigue siendo moderado.",
      factores: [
        { nombre: "Futuros ES nocturnos", peso: 0.31 },
        { nombre: "Mercados europeos", peso: 0.16 },
        { nombre: "Nikkei 225", peso: 0.12 },
        { nombre: "Rendimiento Tesoro 10a", peso: -0.09 },
        { nombre: "VIX", peso: 0.05 },
      ],
      noticias: [
        {
          titulo: "Los futuros avanzan antes de la apertura de Nueva York",
          fuente: "Resumen de mercados",
          url: "#mercados",
        },
        {
          titulo: "El mercado espera los próximos datos de inflación",
          fuente: "Calendario económico",
          url: "#calendario",
        },
      ],
    }
  },
  async historial() {
    return {
      metricas: [
        { etiqueta: "7 días", acierto: 0.86, rango: 0.86 },
        { etiqueta: "30 días", acierto: 0.8, rango: 0.83 },
        { etiqueta: "Total", acierto: 2 / 3, rango: 0.868, dias: 3 },
      ],
      lineasBase: [
        { nombre: "Señal de futuros ES", acierto: 0.85 },
        { nombre: "Siempre alza", acierto: 0.56 },
        { nombre: "Ayer", acierto: 0.55 },
      ],
      dias: [
        {
          fecha: "2026-12-11",
          direccion: "Alza",
          resultado: "+0,34 %",
          acerto: true,
          dentroRango: true,
        },
        {
          fecha: "2026-12-10",
          direccion: "Baja",
          resultado: "−0,12 %",
          acerto: true,
          dentroRango: true,
        },
        {
          fecha: "2026-12-09",
          direccion: "Alza",
          resultado: "−0,08 %",
          acerto: false,
          dentroRango: true,
        },
        {
          fecha: "2026-12-08",
          direccion: "Neutral",
          resultado: "+0,05 %",
          acerto: null,
          dentroRango: true,
        },
      ],
      cierre: { dias: 4, aciertos: 3, evaluados: 4 },
    }
  },
  async calendario(rango) {
    const eventos: EventoEconomico[] = [
      {
        id: 1,
        fechaHora: "2026-12-14T13:30:00Z",
        nombre: "Índice de precios al consumidor (CPI)",
        tipo: "cpi",
        importancia: 3,
        previsto: "0,3 %",
      },
      {
        id: 2,
        fechaHora: "2026-12-14T18:00:00Z",
        nombre: "Subasta del Tesoro a 10 años",
        tipo: "subasta",
        importancia: 2,
      },
      {
        id: 3,
        fechaHora: "2026-12-16T19:00:00Z",
        nombre: "Decisión FOMC",
        tipo: "fomc",
        importancia: 3,
      },
      {
        id: 4,
        fechaHora: "2026-12-18T13:30:00Z",
        nombre: "Solicitudes de desempleo",
        tipo: "empleo",
        importancia: 2,
      },
    ]
    return rango === "hoy" ? eventos.slice(0, 2) : eventos
  },
  async noticias() {
    const ahora = Date.now()
    return [
      {
        id: 1,
        titulo: "Inflation data surprises markets",
        resumen: "La inflación fue menor a lo esperado y los mercados reaccionan con optimismo.",
        url: "https://www.reuters.com/markets/",
        fuente: "Reuters",
        publicadaEn: new Date(ahora - 35 * 60_000).toISOString(),
        categoria: "macro",
        impacto: "sube",
        importancia: 3,
        analisis: "Una menor inflación puede hacer más probable que bajen las tasas de interés.",
      },
      {
        id: 2,
        titulo: "Oil prices jump after supply concerns",
        url: "https://www.bloomberg.com/markets",
        fuente: "Bloomberg",
        publicadaEn: new Date(ahora - 3 * 60 * 60_000).toISOString(),
        categoria: "global",
        impacto: "baja",
        importancia: 3,
        analisis: "El petróleo más caro puede aumentar los costos de las empresas y la inflación.",
      },
      {
        id: 3,
        titulo: "Las empresas tecnológicas presentan resultados mixtos",
        resumen: "Varias empresas tecnológicas reportaron ventas desiguales este trimestre.",
        url: "https://www.cnbc.com/markets/",
        fuente: "CNBC",
        publicadaEn: new Date(ahora - 8 * 60 * 60_000).toISOString(),
        categoria: "empresas",
        impacto: "neutral",
        importancia: 2,
      },
      {
        id: 4,
        titulo: "Fed officials signal patience on rates",
        url: "https://www.wsj.com/news/markets",
        fuente: "The Wall Street Journal",
        publicadaEn: new Date(ahora - 31 * 60 * 60_000).toISOString(),
        categoria: "fed",
        impacto: "neutral",
        importancia: 2,
        analisis:
          "El mercado seguirá atento a los próximos datos antes de esperar cambios en las tasas.",
      },
      {
        id: 5,
        titulo: "Congreso avanza con acuerdo presupuestario",
        resumen: "El acuerdo reduce por ahora la incertidumbre política en Estados Unidos.",
        url: "https://apnews.com/hub/business",
        fuente: "AP",
        publicadaEn: new Date(ahora - 53 * 60 * 60_000).toISOString(),
        categoria: "politica",
        impacto: "sube",
        importancia: 1,
      },
    ]
  },
  async simulacion() {
    return {
      capitalInicial: 10000,
      valorActual: 10284,
      evolucion: [
        { fecha: "02 dic", cartera: 10000, mantener: 10000 },
        { fecha: "04 dic", cartera: 10090, mantener: 10042 },
        { fecha: "08 dic", cartera: 10150, mantener: 10095 },
        { fecha: "10 dic", cartera: 10130, mantener: 10072 },
        { fecha: "12 dic", cartera: 10284, mantener: 10165 },
      ],
      operaciones: [
        { fecha: "12 dic", accion: "Compra y venta VOO", ganancia: 64 },
        { fecha: "11 dic", accion: "Sin operar", ganancia: 0 },
        { fecha: "10 dic", accion: "Compra y venta VOO", ganancia: -20 },
      ],
    }
  },
  async ajustes() {
    return {
      rol: "admin",
      avisos: { noticias: true, premarket: true, resultado: true, nocturna: false },
    }
  },
  async guardarAjustes(avisos) {
    localStorage.setItem(CLAVE_AVISOS, JSON.stringify(avisos))
  },
  async estadoPipeline() {
    return {
      tareas: [
        { tarea: "Ingesta", estado: "ok", inicio: "2026-12-14T13:42:00Z", registros: 84 },
        { tarea: "Premarket", estado: "ok", inicio: "2026-12-14T13:50:00Z", registros: 2 },
        { tarea: "Resultado", estado: "ok", inicio: "2026-12-11T14:40:00Z", registros: 2 },
        {
          tarea: "Entrenamiento",
          estado: "error",
          inicio: "2026-12-13T23:00:00Z",
          registros: 0,
          error: "Datos insuficientes",
        },
      ],
      modeloActivo: {
        version: "v1.4",
        algoritmo: "LightGBM calibrado",
        aciertoBacktest: 0.569,
        coberturaRango: 0.868,
      },
    }
  },
}

type Fila = Record<string, unknown>
const numero = (value: unknown) => Number(value ?? 0)
const activoDe = (serie: unknown): Activo => (serie === "ES=F" ? "ES=F" : "VOO")
const aciertoBacktest = (fila: Fila | null | undefined) =>
  numero((fila?.modelo as Fila | null | undefined)?.acierto_backtest)

function aPrediccion(fila: Fila): Prediccion {
  const serie = fila.serie as Fila | null
  return {
    id: numero(fila.id),
    activo: activoDe(serie?.codigo),
    fecha: String(fila.fecha_objetivo),
    momento: fila.momento === "nocturna" ? "nocturna" : "premarket",
    probAlza: numero(fila.prob_alza),
    direccion: fila.direccion === "baja" || fila.direccion === "neutral" ? fila.direccion : "alza",
    confianza: fila.confianza === "alta" || fila.confianza === "baja" ? fila.confianza : "media",
    variacionEsperadaPct: numero(fila.variacion_esperada_pct),
    rangoBajoPct: numero(fila.rango_bajo_pct),
    rangoAltoPct: numero(fila.rango_alto_pct),
    explicacion: String(fila.explicacion ?? "Sin explicación disponible."),
    generadaEn: fila.generada_en ? String(fila.generada_en) : undefined,
  }
}

function aPrediccionCierre(fila: Fila): PrediccionCierre {
  const momento: MomentoCierre =
    fila.momento === "sesion" ? "sesion" : fila.momento === "nocturna" ? "nocturna" : "premarket"
  return {
    fecha: String(fila.fecha_objetivo),
    momento,
    generadaEn: String(fila.generada_en),
    cierreAnterior: numero(fila.cierre_anterior),
    probAlza: numero(fila.prob_alza),
    direccion: fila.direccion === "baja" || fila.direccion === "neutral" ? fila.direccion : "alza",
    aciertoBacktest: numero(fila.acierto_backtest),
    variacionActualPct: numero(fila.variacion_actual_pct),
    variacionEsperadaPct: numero(fila.variacion_esperada_pct),
    rangoBajoPct: numero(fila.rango_bajo_pct),
    rangoAltoPct: numero(fila.rango_alto_pct),
  }
}

function aRangoDia(fila: Fila): RangoDia {
  return {
    fecha: String(fila.fecha_objetivo),
    momento: fila.momento === "nocturna" ? "nocturna" : "premarket",
    precioReferencia: numero(fila.precio_referencia),
    rangoEsperadoPct: numero(fila.rango_esperado_pct),
    caidaP20Pct: numero(fila.caida_p20_pct),
    subidaP80Pct: numero(fila.subida_p80_pct),
    precioCompra: numero(fila.precio_compra),
    precioBajo: numero(fila.precio_bajo),
    precioAlto: numero(fila.precio_alto),
    evento: fila.evento ? String(fila.evento) : undefined,
    multiplicadorEvento: numero(fila.multiplicador_evento) || 1,
  }
}

/** Mercados que se muestran en Hoy, en este orden. */
export const MERCADOS_GLOBALES = [
  { codigo: "ES=F", nombre: "Futuros ES" },
  { codigo: "^STOXX50E", nombre: "Euro Stoxx 50" },
  { codigo: "^N225", nombre: "Nikkei 225" },
  { codigo: "^GDAXI", nombre: "DAX" },
] as const

const formatoValor = new Intl.NumberFormat("es-PE", { maximumFractionDigits: 2 })

/**
 * Arma la lista de mercados de Hoy a partir de los últimos cierres diarios (ordenados del más
 * reciente al más antiguo) y de las dos últimas observaciones del bono a 10 años (DGS10, en %).
 * Para los futuros ES usa, si existen, el precio de la última captura horaria y la variación nocturna
 * que guardó la predicción premarket: el cierre diario del ES todavía es el de ayer antes de la apertura.
 */
export function armarMercados(
  precios: Array<{ codigo: string; cierre: number }>,
  bono: number[],
  es?: { precio?: number; variacionPct?: number },
): Array<{ nombre: string; valor: string; variacion: number }> {
  const salida: Array<{ nombre: string; valor: string; variacion: number }> = []
  for (const mercado of MERCADOS_GLOBALES) {
    const cierres = precios.filter((p) => p.codigo === mercado.codigo).map((p) => p.cierre)
    const esFuturos = mercado.codigo === "ES=F"
    const valor = esFuturos && es?.precio !== undefined ? es.precio : cierres[0]
    if (valor === undefined) continue
    const variacion =
      esFuturos && es?.variacionPct !== undefined
        ? es.variacionPct
        : cierres.length >= 2 && cierres[1] !== 0
          ? (cierres[0] / cierres[1] - 1) * 100
          : 0
    salida.push({ nombre: mercado.nombre, valor: formatoValor.format(valor), variacion })
  }
  if (bono.length > 0) {
    salida.push({
      nombre: "Rend. Tesoro 10a",
      valor: `${formatoValor.format(bono[0])} %`,
      // Para un rendimiento, la variación es la diferencia en puntos porcentuales.
      variacion: bono.length >= 2 ? bono[0] - bono[1] : 0,
    })
  }
  return salida
}

/** Adaptador de lectura de las tablas y vista publicadas por las migraciones de Supabase. */
/** Resume el historial de aciertos: los días vienen del más reciente al más antiguo. */
export function resumirHistorial(
  filas: Fila[],
  aciertoSenal: number,
  aciertoSiempreAlza: number,
): HistorialDatos {
  const dias = filas.map((f) => ({
    fecha: String(f.fecha),
    direccion: String(f.direccion),
    resultado: `${numero(f.variacion_pct).toFixed(2)} %`,
    acerto:
      String(f.direccion).toLowerCase() === "neutral" || f.acerto === null
        ? null
        : Boolean(f.acerto),
    dentroRango: Boolean(f.dentro_rango),
  }))
  const tasa = (lista: typeof dias, campo: "acerto" | "dentroRango") => {
    const evaluables = campo === "acerto" ? lista.filter((d) => d.acerto !== null) : lista
    return evaluables.length ? evaluables.filter((d) => d[campo]).length / evaluables.length : 0
  }
  const ventana = (etiqueta: string, n?: number) => {
    const lista = n ? dias.slice(0, n) : dias
    const evaluados = lista.filter((dia) => dia.acerto !== null)
    return {
      etiqueta,
      acierto: tasa(lista, "acerto"),
      rango: tasa(lista, "dentroRango"),
      dias: evaluados.length,
    }
  }
  return {
    metricas: [ventana("7 días", 7), ventana("30 días", 30), ventana("Total")],
    lineasBase: [
      { nombre: "Señal de futuros ES (backtest)", acierto: aciertoSenal },
      { nombre: "Siempre alza (histórico)", acierto: aciertoSiempreAlza },
    ].filter((base) => base.acierto > 0),
    dias: dias.slice(0, 30),
  }
}

export function datosSupabase(
  url: string,
  key: string,
  cliente: SupabaseClient = clienteSupabase ?? createClient(url, key),
): FuenteDatos {
  const supabase = cliente
  const predicciones = new Map<number, Fila>()
  const obtenerPrediccion = async (activo: Activo, momento: Momento) => {
    const { data, error } = await supabase
      .from("prediccion")
      .select("*, serie:serie_id!inner(codigo), modelo:modelo_id(acierto_backtest)")
      .eq("momento", momento)
      .eq("serie.codigo", activo)
      .order("fecha_objetivo", { ascending: false })
      .limit(1)
      .maybeSingle()
    if (error) throw error
    const fila = data as unknown as Fila | null
    if (fila) predicciones.set(numero(fila.id), fila)
    return fila
  }
  const obtenerMercados = async (premarket: Fila | null) => {
    const [precios, bono, puntual] = await Promise.all([
      supabase
        .from("precio_diario")
        .select("fecha, cierre, serie:serie_id!inner(codigo)")
        .in(
          "serie.codigo",
          MERCADOS_GLOBALES.map((m) => m.codigo),
        )
        .order("fecha", { ascending: false })
        .limit(60),
      supabase
        .from("observacion")
        .select("fecha, valor, serie:serie_id!inner(codigo)")
        .eq("serie.codigo", "DGS10")
        .order("fecha", { ascending: false })
        .limit(2),
      supabase
        .from("precio_puntual")
        .select("precio, capturado_en, serie:serie_id!inner(codigo)")
        .eq("serie.codigo", "ES=F")
        .order("capturado_en", { ascending: false })
        .limit(1),
    ])
    for (const respuesta of [precios, bono, puntual]) if (respuesta.error) throw respuesta.error
    const filasPrecios = (precios.data ?? []) as unknown as Fila[]
    const factores = (premarket?.factores ?? {}) as Fila
    const ultimoEs = ((puntual.data ?? []) as unknown as Fila[])[0]
    return armarMercados(
      filasPrecios.map((f) => ({
        codigo: String((f.serie as Fila | null)?.codigo),
        cierre: numero(f.cierre),
      })),
      ((bono.data ?? []) as unknown as Fila[]).map((f) => numero(f.valor)),
      {
        precio: ultimoEs ? numero(ultimoEs.precio) : undefined,
        variacionPct:
          factores.es_overnight_pct === undefined ? undefined : numero(factores.es_overnight_pct),
      },
    )
  }
  const obtenerRango = async (fechaObjetivo: string) => {
    const { data, error } = await supabase
      .from("prediccion_rango")
      .select("*, serie:serie_id!inner(codigo)")
      .eq("fecha_objetivo", fechaObjetivo)
      .eq("serie.codigo", "VOO")
      .order("momento", { ascending: false })
      .limit(2)
    if (error) throw error
    const filas = (data ?? []) as unknown as Fila[]
    const fila = filas.find((valor) => valor.momento === "premarket") ?? filas[0]
    return fila ? aRangoDia(fila) : undefined
  }
  const obtenerCierreAnterior = async (fechaObjetivo: string) => {
    const { data, error } = await supabase
      .from("precio_diario")
      .select("fecha, cierre, serie:serie_id!inner(codigo)")
      .eq("serie.codigo", "VOO")
      .lt("fecha", fechaObjetivo)
      .order("fecha", { ascending: false })
      .limit(1)
    if (error) throw error
    const fila = ((data ?? []) as unknown as Fila[])[0]
    return fila ? numero(fila.cierre) : undefined
  }
  const obtenerEnVivo = async (): Promise<PrecioEnVivo | undefined> => {
    const [puntual, diarios] = await Promise.all([
      supabase
        .from("precio_puntual")
        .select("precio, capturado_en, serie:serie_id!inner(codigo)")
        .eq("serie.codigo", "VOO")
        .order("capturado_en", { ascending: false })
        .limit(1),
      supabase
        .from("precio_diario")
        .select("fecha, apertura, cierre, serie:serie_id!inner(codigo)")
        .eq("serie.codigo", "VOO")
        .order("fecha", { ascending: false })
        .limit(3),
    ])
    if (puntual.error) throw puntual.error
    if (diarios.error) throw diarios.error
    const captura = ((puntual.data ?? []) as unknown as Fila[])[0]
    if (!captura) return undefined
    const fechaCaptura = fechaNuevaYork(String(captura.capturado_en))
    const filas = (diarios.data ?? []) as unknown as Fila[]
    const hoy = filas.find((fila) => String(fila.fecha) === fechaCaptura)
    const anterior = filas.find((fila) => String(fila.fecha) < fechaCaptura)
    return {
      precio: numero(captura.precio),
      capturadoEn: String(captura.capturado_en),
      cierreAnterior: anterior ? numero(anterior.cierre) : undefined,
      aperturaHoy:
        hoy?.apertura === null || hoy?.apertura === undefined ? undefined : numero(hoy.apertura),
    }
  }
  /** Complementa la pantalla: si algo falla, simplemente no se muestra. */
  const obtenerUltimaSesion = async (activo: Activo): Promise<UltimaSesionDatos | undefined> => {
    try {
      const { data, error } = await supabase
        .from("v_acierto")
        .select("fecha, direccion, variacion_pct, acerto, serie:serie_id!inner(codigo)")
        .eq("serie.codigo", activo)
        .eq("momento", "premarket")
        .order("fecha", { ascending: false })
        .limit(1)
      const abrio = ((data ?? []) as unknown as Fila[])[0]
      if (error || !abrio) return undefined
      const fechaSesion = String(abrio.fecha)
      const aDireccion = (valor: unknown) =>
        valor === "alza" || valor === "baja" ? valor : ("neutral" as const)
      const salida: UltimaSesionDatos = {
        fecha: fechaSesion,
        apertura: {
          realPct: numero(abrio.variacion_pct),
          direccion: aDireccion(abrio.direccion),
          acerto: typeof abrio.acerto === "boolean" ? abrio.acerto : null,
        },
      }
      if (activo !== "VOO") return salida
      const [evaluado, precios] = await Promise.all([
        supabase
          .from("v_acierto_cierre")
          .select("direccion, variacion_pct, acerto, serie:serie_id!inner(codigo)")
          .eq("serie.codigo", "VOO")
          .eq("fecha", fechaSesion)
          .limit(1),
        supabase
          .from("precio_diario")
          .select("fecha, cierre, serie:serie_id!inner(codigo)")
          .eq("serie.codigo", "VOO")
          .lte("fecha", fechaSesion)
          .order("fecha", { ascending: false })
          .limit(2),
      ])
      const cerro = ((evaluado.data ?? []) as unknown as Fila[])[0]
      const [dia, anterior] = (precios.data ?? []) as unknown as Fila[]
      if (cerro) {
        salida.cierre = {
          realPct: numero(cerro.variacion_pct),
          direccion: aDireccion(cerro.direccion),
          acerto: typeof cerro.acerto === "boolean" ? cerro.acerto : null,
        }
      } else if (dia && anterior && String(dia.fecha) === fechaSesion && numero(anterior.cierre)) {
        // Días anteriores a la predicción de cierre: solo se muestra lo que pasó.
        salida.cierre = {
          realPct: (numero(dia.cierre) / numero(anterior.cierre) - 1) * 100,
          acerto: null,
        }
      }
      return salida
    } catch {
      return undefined
    }
  }
  // La migración puede aún no estar aplicada: esta mejora nunca debe impedir mostrar Hoy.
  const obtenerCierre = async (fechaObjetivo: string) => {
    try {
      const { data, error } = await supabase
        .from("prediccion_cierre")
        .select("*, serie:serie_id!inner(codigo)")
        .eq("serie.codigo", "VOO")
        .eq("fecha_objetivo", fechaObjetivo)
        .in("momento", ["nocturna", "premarket", "sesion"])
      if (error) return undefined
      const filas = (data ?? []) as unknown as Fila[]
      const previa =
        filas.find((fila) => fila.momento === "premarket") ??
        filas.find((fila) => fila.momento === "nocturna")
      const sesion = filas.find((fila) => fila.momento === "sesion")
      if (!previa && !sesion) return undefined
      return {
        previa: previa ? aPrediccionCierre(previa) : undefined,
        sesion: sesion ? aPrediccionCierre(sesion) : undefined,
      }
    } catch {
      return undefined
    }
  }
  return {
    async hoy(activo) {
      const prediccionesEnCurso = Promise.all([
        obtenerPrediccion(activo, "premarket"),
        obtenerPrediccion(activo, "nocturna"),
      ])
      // No depende de la predicción: sale en paralelo con la primera ronda.
      const ultimaSesionEnCurso = obtenerUltimaSesion(activo)
      const [preFila, nocheFila] = await prediccionesEnCurso
      // Terminada la sesión ya existe la fila nocturna del día siguiente: esa es la que interesa.
      const haySesionNueva =
        !!nocheFila &&
        (!preFila || String(nocheFila.fecha_objetivo) > String(preFila.fecha_objetivo))
      const senal = haySesionNueva ? nocheFila : preFila
      const [mercados, rango, enVivo, cierreAnterior, cierre, ultimaSesion] = await Promise.all([
        obtenerMercados(preFila),
        activo === "VOO" && senal
          ? obtenerRango(String(senal.fecha_objetivo))
          : Promise.resolve(undefined),
        activo === "VOO" ? obtenerEnVivo() : Promise.resolve(undefined),
        activo === "VOO" && senal
          ? obtenerCierreAnterior(String(senal.fecha_objetivo))
          : Promise.resolve(undefined),
        activo === "VOO" && senal
          ? obtenerCierre(String(senal.fecha_objetivo))
          : Promise.resolve(undefined),
        ultimaSesionEnCurso,
      ])
      return {
        activo,
        premarket: aPrediccion(senal ?? {}),
        nocturna: aPrediccion(nocheFila ?? preFila ?? {}),
        metodo: "Señal: futuros ES (variación nocturna)",
        aciertoHistorico: aciertoBacktest(preFila ?? nocheFila),
        rango,
        cierreAnterior,
        cierre,
        ultimaSesion,
        enVivo,
        mercados,
      }
    },
    async explicacion(prediccionId) {
      // La fila ya llegó completa al cargar Hoy: pedirla otra vez añadía una espera más.
      let fila = predicciones.get(prediccionId)
      if (!fila) {
        const { data, error } = await supabase
          .from("prediccion")
          .select("explicacion, factores")
          .eq("id", prediccionId)
          .single()
        if (error) throw error
        fila = data as unknown as Fila
      }
      const factores = Array.isArray(fila.factores) ? (fila.factores as Array<Fila>) : []
      return {
        texto: String(fila.explicacion ?? "Sin explicación disponible."),
        factores: factores.map((f) => ({ nombre: String(f.nombre), peso: numero(f.peso) })),
        noticias: [],
      }
    },
    async historial(activo) {
      const [historial, modelos, cierre] = await Promise.all([
        supabase
          .from("v_acierto")
          .select("*, serie:serie_id!inner(codigo)")
          .eq("serie.codigo", activo)
          .eq("momento", "premarket")
          .order("fecha", { ascending: false })
          .limit(2000),
        supabase
          .from("prediccion")
          .select("momento, serie:serie_id!inner(codigo), modelo:modelo_id(acierto_backtest)")
          .eq("serie.codigo", activo)
          .order("fecha_objetivo", { ascending: false })
          .limit(4),
        activo === "VOO"
          ? (async () => {
              try {
                return await supabase
                  .from("v_acierto_cierre")
                  .select("fecha, acerto, serie:serie_id!inner(codigo)")
                  .eq("serie.codigo", "VOO")
                  .order("fecha", { ascending: false })
                  .limit(2000)
              } catch {
                return { data: null, error: true }
              }
            })()
          : Promise.resolve({ data: null, error: null }),
      ])
      if (historial.error) throw historial.error
      if (modelos.error) throw modelos.error
      const filas = (modelos.data ?? []) as unknown as Fila[]
      const resultado = resumirHistorial(
        (historial.data ?? []) as unknown as Fila[],
        aciertoBacktest(filas.find((f) => f.momento === "premarket")),
        aciertoBacktest(filas.find((f) => f.momento === "nocturna")),
      )
      // La vista también es opcional durante el despliegue de la migración.
      if (!cierre.error && activo === "VOO") {
        const diasCierre = (cierre.data ?? []) as unknown as Fila[]
        resultado.cierre = {
          dias: diasCierre.length,
          aciertos: diasCierre.filter((fila) => fila.acerto === true).length,
          evaluados: diasCierre.filter((fila) => fila.acerto !== null).length,
        }
      }
      return resultado
    },
    async calendario(rango) {
      // "hoy" = próximos 3 días; "semana" = próximos 7 días.
      const ahora = new Date()
      const hasta = new Date(ahora.getTime() + (rango === "hoy" ? 3 : 7) * 86_400_000)
      const limite = 50
      const [enPeriodo, siguiente] = await Promise.all([
        supabase
          .from("evento_economico")
          .select("*")
          .gte("fecha_hora", ahora.toISOString())
          .lte("fecha_hora", hasta.toISOString())
          .order("fecha_hora")
          .limit(limite),
        supabase
          .from("evento_economico")
          .select("*")
          .gt("fecha_hora", hasta.toISOString())
          .gte("importancia", 3)
          .order("fecha_hora")
          .limit(1),
      ])
      for (const respuesta of [enPeriodo, siguiente]) if (respuesta.error) throw respuesta.error
      const aEvento = (f: Fila, fueraDelPeriodo = false): EventoEconomico => ({
        id: numero(f.id),
        fechaHora: String(f.fecha_hora),
        nombre: String(f.nombre),
        tipo: String(f.tipo),
        importancia: numero(f.importancia),
        previsto: f.previsto ? String(f.previsto) : undefined,
        real: f.real ? String(f.real) : undefined,
        fueraDelPeriodo,
      })
      return [
        ...((enPeriodo.data ?? []) as unknown as Fila[]).map((f) => aEvento(f)),
        ...((siguiente.data ?? []) as unknown as Fila[]).map((f) => aEvento(f, true)),
      ]
    },
    async noticias() {
      const desde = new Date(Date.now() - 72 * 60 * 60_000).toISOString()
      const { data, error } = await supabase
        .from("noticia")
        .select(
          "id, titulo, url, publicada_en, categoria, resumen_es, impacto, importancia, analisis, fuente:fuente_id(nombre)",
        )
        .gte("publicada_en", desde)
        .order("publicada_en", { ascending: false })
        .limit(60)
      if (error) throw error
      return ((data ?? []) as unknown as Fila[]).map((fila) => {
        const fuente = fila.fuente as Fila | null
        const categoria = ["fed", "politica", "macro", "empresas", "global"].includes(
          String(fila.categoria),
        )
          ? (fila.categoria as NoticiaDatos["categoria"])
          : undefined
        const impacto = ["sube", "baja", "neutral"].includes(String(fila.impacto))
          ? (fila.impacto as NoticiaDatos["impacto"])
          : undefined
        const importancia = [1, 2, 3].includes(numero(fila.importancia))
          ? (numero(fila.importancia) as 1 | 2 | 3)
          : undefined
        return {
          id: numero(fila.id),
          titulo: String(fila.titulo),
          resumen: fila.resumen_es ? String(fila.resumen_es) : undefined,
          url: String(fila.url),
          fuente: String(fuente?.nombre ?? "Fuente"),
          publicadaEn: String(fila.publicada_en),
          categoria,
          impacto,
          importancia,
          analisis: fila.analisis ? String(fila.analisis) : undefined,
        }
      })
    },
    async simulacion(activo) {
      const { data: cartera, error } = await supabase
        .from("cartera_simulada")
        .select(
          "id, capital_inicial, serie:serie_id!inner(codigo), operacion_simulada(fecha, accion, ganancia)",
        )
        .eq("serie.codigo", activo)
        .limit(1)
        .maybeSingle()
      if (error) throw error
      if (!cartera) {
        return { capitalInicial: 10000, valorActual: 10000, evolucion: [], operaciones: [] }
      }
      const fila = cartera as unknown as Fila
      const capital = numero(fila.capital_inicial)
      const operaciones = (
        Array.isArray(fila.operacion_simulada) ? fila.operacion_simulada : []
      ) as Fila[]
      const { data: evolucion, error: errorEvolucion } = await supabase
        .from("v_cartera_evolucion")
        .select("fecha, valor_cartera, valor_mantener")
        .eq("cartera_id", fila.id)
        .order("fecha")
      if (errorEvolucion) throw errorEvolucion
      const historial = (evolucion ?? []) as unknown as Fila[]
      const operacionesOrdenadas = [...operaciones].sort((a, b) =>
        String(b.fecha).localeCompare(String(a.fecha)),
      )
      return {
        capitalInicial: capital,
        valorActual:
          historial.length > 0
            ? numero(historial[historial.length - 1].valor_cartera)
            : capital + operaciones.reduce((total, op) => total + numero(op.ganancia), 0),
        evolucion: historial.map((filaEvolucion) => ({
          fecha: String(filaEvolucion.fecha),
          cartera: numero(filaEvolucion.valor_cartera),
          mantener: numero(filaEvolucion.valor_mantener),
        })),
        operaciones: operacionesOrdenadas.map((op) => ({
          fecha: String(op.fecha),
          accion:
            op.accion === "compra"
              ? `Compra y venta ${activo === "VOO" ? "VOO" : "ES"}`
              : "Sin operar",
          ganancia: numero(op.ganancia),
        })),
      }
    },
    // Sin inicio de sesión (ADR-020) no hay perfil: los avisos se guardan en este dispositivo.
    async ajustes() {
      return { rol: "admin", avisos: leerAvisosLocales() }
    },
    async estadoPipeline() {
      const { data, error } = await supabase
        .from("ejecucion_pipeline")
        .select("*")
        .order("inicio", { ascending: false })
        .limit(10)
      if (error) throw error
      return {
        tareas: ((data ?? []) as unknown as Fila[]).map((f) => ({
          tarea: String(f.tarea),
          estado: f.estado === "error" ? "error" : "ok",
          inicio: String(f.inicio),
          registros: numero(f.registros),
          error: f.error ? String(f.error) : undefined,
        })),
      }
    },
    async guardarAjustes(avisos) {
      localStorage.setItem(CLAVE_AVISOS, JSON.stringify(avisos))
    },
  }
}

function fechaNuevaYork(fecha: string) {
  const partes = new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/New_York",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date(fecha))
  const parte = (tipo: string) => partes.find((valor) => valor.type === tipo)?.value ?? ""
  return `${parte("year")}-${parte("month")}-${parte("day")}`
}

const CLAVE_AVISOS = "apertura.avisos"
const AVISOS_POR_DEFECTO: AjustesDatos["avisos"] = {
  noticias: true,
  premarket: true,
  resultado: true,
  nocturna: false,
}

function leerAvisosLocales(): AjustesDatos["avisos"] {
  try {
    const guardado = JSON.parse(localStorage.getItem(CLAVE_AVISOS) ?? "null") as Partial<
      AjustesDatos["avisos"]
    > | null
    return { ...AVISOS_POR_DEFECTO, ...(guardado ?? {}) }
  } catch {
    return AVISOS_POR_DEFECTO
  }
}

export function crearFuenteDatos(
  env: Record<string, string | undefined> = import.meta.env,
): FuenteDatos {
  const url = env.VITE_SUPABASE_URL
  const key = env.VITE_SUPABASE_PUBLISHABLE_KEY
  return url && key
    ? datosSupabase(
        url,
        key,
        clienteSupabase && url === urlSupabase && key === claveSupabase
          ? clienteSupabase
          : createClient(url, key),
      )
    : datosEjemplo
}

export const fuenteDatos = crearFuenteDatos()
export const esModoDemo = !(
  import.meta.env.VITE_SUPABASE_URL && import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY
)
