import { Popover } from "radix-ui"
import { useEffect, useState } from "react"
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  ExternalLink,
  Info,
  Minus,
  MoonStar,
  Share,
  TrendingDown,
  TrendingUp,
} from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Progress } from "@/components/ui/progress"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Button } from "@/components/ui/button"
import type {
  AjustesDatos,
  EstadoPipeline,
  EventoEconomico,
  ExplicacionDatos,
  HistorialDatos,
  HoyDatos,
  NoticiaDatos,
  PrecioEnVivo,
  RangoDia,
  SimulacionDatos,
} from "@/lib/datos"
import { animoDelDia } from "@/lib/datos/animo"
import { estadoSenal, formatoHoras, primeraMayuscula } from "@/lib/formato"
import { resumenDelDia } from "@/lib/resumen"
import {
  activarAvisos,
  actualizarAvisos,
  desactivarAvisos,
  estadoAvisos,
  type EstadoAvisos,
} from "@/lib/avisos"
import {
  borrarAlerta,
  guardarAlerta,
  listarAlertas,
  textoAlerta,
  type AlertaPrecio,
  type TipoAlerta,
} from "@/lib/alertas"

const porcentaje = new Intl.NumberFormat("es-PE", { style: "percent", maximumFractionDigits: 1 })
const numero = new Intl.NumberFormat("es-PE", { maximumFractionDigits: 2 })
const moneda = new Intl.NumberFormat("es-PE", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
})
const numeroCompacto = new Intl.NumberFormat("es-PE", {
  notation: "compact",
  maximumFractionDigits: 1,
})
const monedaCompacta = { format: (valor: number) => "$" + numeroCompacto.format(valor) }
const monedaDos = new Intl.NumberFormat("es-PE", {
  style: "currency",
  currency: "USD",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})
const fechaLarga = new Intl.DateTimeFormat("es-PE", {
  weekday: "long",
  day: "numeric",
  month: "long",
  timeZone: "America/New_York",
})
const fechaCorta = new Intl.DateTimeFormat("es-PE", {
  day: "numeric",
  month: "short",
  timeZone: "UTC",
})

function Variacion({ value }: { value: number }) {
  const positiva = value >= 0
  return (
    <span className={"market-change " + (positiva ? "positive" : "negative")}>
      {positiva ? "+" : ""}
      {numero.format(value)} %
    </span>
  )
}

function conSigno(valor: number) {
  return formatearVariacion(valor)
}

/** Evita que un valor ya firmado se muestre como "+ −0,12 %". */
export function formatearVariacion(valor: number) {
  const signo = valor > 0 ? "+" : valor < 0 ? "−" : ""
  return `${signo}${numero.format(Math.abs(valor))} %`
}

export function valorPorcentaje(texto: string) {
  const limpio = texto
    .replaceAll("−", "-")
    .replace(/[^\d,.-]/g, "")
    .replace(",", ".")
  return Number(limpio) || 0
}

function partesNuevaYork(ahora: Date) {
  return new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    weekday: "short",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(ahora)
}

function parteNuevaYork(ahora: Date, tipo: string) {
  return partesNuevaYork(ahora).find((parte) => parte.type === tipo)?.value ?? ""
}

export function claveDiaNuevaYork(fecha: Date | string) {
  const valor = new Date(fecha)
  return `${parteNuevaYork(valor, "year")}-${parteNuevaYork(valor, "month")}-${parteNuevaYork(valor, "day")}`
}

/** Horario regular NYSE en zona Nueva York; el pipeline ya descarta sus feriados. */
export function mercadoAbiertoNuevaYork(ahora: Date) {
  const semana = parteNuevaYork(ahora, "weekday")
  const minutos =
    Number(parteNuevaYork(ahora, "hour")) * 60 + Number(parteNuevaYork(ahora, "minute"))
  return !["Sat", "Sun"].includes(semana) && minutos >= 9 * 60 + 30 && minutos < 16 * 60
}

export function esPrecioEnVivoVisible(capturadoEn: string, ahora = new Date()) {
  const captura = new Date(capturadoEn)
  if (claveDiaNuevaYork(captura) !== claveDiaNuevaYork(ahora)) return false
  return mercadoAbiertoNuevaYork(ahora) || ahora.getTime() - captura.getTime() <= 30 * 60_000
}

function Rango({
  bajo,
  alto,
  cierreAnterior,
}: {
  bajo: number
  alto: number
  cierreAnterior?: number
}) {
  const limite = Math.max(Math.abs(bajo), Math.abs(alto), 0.5) * 1.25
  const posicion = (valor: number) => ((valor + limite) / (2 * limite)) * 100
  const precio = (porcentaje: number) =>
    cierreAnterior === undefined ? undefined : cierreAnterior * (1 + porcentaje / 100)
  return (
    <div className="range" aria-label={"Rango esperado de " + bajo + " a " + alto + " por ciento"}>
      <div className="range-track">
        <span
          style={{ left: posicion(bajo) + "%", width: posicion(alto) - posicion(bajo) + "%" }}
        />
        <i style={{ left: posicion(0) + "%" }} title="Cierre de ayer" />
      </div>
      <div className="range-meta">
        <span>{precio(bajo) === undefined ? conSigno(bajo) : monedaDos.format(precio(bajo)!)}</span>
        <span className="range-center">cierre de ayer</span>
        <span>{precio(alto) === undefined ? conSigno(alto) : monedaDos.format(precio(alto)!)}</span>
      </div>
    </div>
  )
}

/** Botón "¿Qué significa?": la explicación se dibuja fuera de la tarjeta y nunca se sale de la pantalla. */
function Ayuda({ titulo, children }: { titulo: string; children: React.ReactNode }) {
  return (
    <Popover.Root>
      <Popover.Trigger className="info-help" aria-label={`Qué significa ${titulo}`}>
        <Info size={15} aria-hidden="true" />
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content className="info-help-burbuja" sideOffset={6} collisionPadding={16}>
          {children}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  )
}

function TarjetaRangoDia({
  rango,
  futuro,
  precioActual,
}: {
  rango: RangoDia
  futuro: boolean
  precioActual?: number
}) {
  const [mensajeAlerta, setMensajeAlerta] = useState("")
  const amplitud = Math.max(rango.precioAlto - rango.precioBajo, Number.EPSILON)
  const referencia = Math.min(
    100,
    Math.max(0, ((rango.precioReferencia - rango.precioBajo) / amplitud) * 100),
  )
  const precio =
    precioActual === undefined
      ? undefined
      : Math.min(100, Math.max(0, ((precioActual - rango.precioBajo) / amplitud) * 100))
  return (
    <Card className="day-range-card">
      <CardHeader>
        <CardTitle>
          {futuro ? "Rango de mañana" : "Rango de hoy"}{" "}
          <Ayuda titulo="rango">
            Entre qué precios suele moverse VOO durante el día, según qué tan agitado está el
            mercado (VIX).
          </Ayuda>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <p className="day-range-main">
          VOO se moverá normalmente entre <b>{monedaDos.format(rango.precioBajo)}</b> y{" "}
          <b>{monedaDos.format(rango.precioAlto)}</b>
        </p>
        <p className="subtle">Movimiento típico: ±{numero.format(rango.rangoEsperadoPct / 2)} %</p>
        <div className="day-range-bar" role="img" aria-label="Rango estimado de VOO">
          <span className="day-range-reference" style={{ left: `${referencia}%` }} />
          {precio !== undefined && (
            <span className="day-range-current" style={{ left: `${precio}%` }} />
          )}
        </div>
        <div className="day-range-labels">
          <span>{monedaDos.format(rango.precioBajo)}</span>
          <span>Referencia {monedaDos.format(rango.precioReferencia)}</span>
          <span>{monedaDos.format(rango.precioAlto)}</span>
        </div>
        <div className="buy-cheap">
          <b>Para comprar más barato</b>
          <Ayuda titulo="orden límite">
            Una orden de compra que solo se ejecuta si el precio baja hasta el valor que eliges.
          </Ayuda>
          <p>
            Orden límite en {monedaDos.format(rango.precioCompra)} ({conSigno(rango.caidaP20Pct)}{" "}
            bajo la apertura). Se alcanza ~1 de cada 6 días; si no se llena, no compras ese día.
          </p>
          {!futuro && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                void guardarAlerta("compra")
                  .then(() => setMensajeAlerta("Te avisaremos si llega a este precio."))
                  .catch((error: unknown) =>
                    setMensajeAlerta(
                      error instanceof Error ? error.message : "No se pudo crear la alerta.",
                    ),
                  )
              }}
            >
              Avísame si llega a este precio
            </Button>
          )}
          {mensajeAlerta && <p className="fine-print alerta-mensaje">{mensajeAlerta}</p>}
        </div>
        {rango.evento && (
          <Badge className="day-range-event">
            Día de {rango.evento}: se espera más movimiento (×
            {numero.format(rango.multiplicadorEvento)})
          </Badge>
        )}
        <small className="fine-print">
          Basado en la volatilidad reciente y el VIX. No es una recomendación de inversión.
        </small>
      </CardContent>
    </Card>
  )
}

function TarjetaEnVivo({
  datos,
  senal,
  rango,
  ahora,
}: {
  datos: PrecioEnVivo
  senal: HoyDatos["premarket"]
  rango?: RangoDia
  ahora: Date
}) {
  const abierto = mercadoAbiertoNuevaYork(ahora)
  const variacionCierre =
    datos.cierreAnterior && datos.cierreAnterior > 0
      ? (datos.precio / datos.cierreAnterior - 1) * 100
      : undefined
  const variacionApertura =
    datos.aperturaHoy && datos.aperturaHoy > 0
      ? (datos.precio / datos.aperturaHoy - 1) * 100
      : undefined
  const aperturaReal =
    datos.aperturaHoy && datos.cierreAnterior && datos.cierreAnterior > 0
      ? (datos.aperturaHoy / datos.cierreAnterior - 1) * 100
      : undefined
  const evaluada = senal.direccion !== "neutral" && aperturaReal !== undefined
  const acerto =
    evaluada &&
    ((senal.direccion === "alza" && aperturaReal >= 0) ||
      (senal.direccion === "baja" && aperturaReal < 0))
  const minutos = Math.max(
    0,
    Math.floor((ahora.getTime() - new Date(datos.capturadoEn).getTime()) / 60_000),
  )
  return (
    <Card className="live-card">
      <CardHeader>
        <CardTitle>
          {abierto ? "En vivo" : "Cierre de hoy"}{" "}
          <Ayuda titulo="precio en vivo">El precio más reciente disponible de VOO.</Ayuda>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <strong className="live-price">VOO ahora: {monedaDos.format(datos.precio)}</strong>
        {variacionCierre !== undefined && (
          <p className={variacionCierre >= 0 ? "positive" : "negative"}>
            {formatearVariacion(variacionCierre)} desde el cierre anterior
          </p>
        )}
        {variacionApertura !== undefined && (
          <p className="subtle">Desde la apertura: {formatearVariacion(variacionApertura)}</p>
        )}
        {evaluada && (
          <p className="live-signal">
            La señal dijo {senal.direccion === "alza" ? "SUBE" : "BAJA"} · abrió{" "}
            {formatearVariacion(aperturaReal!)} {acerto ? "✓" : "✗"}
          </p>
        )}
        {rango && datos.precio <= rango.precioCompra && (
          <Badge className="live-buy">Ya está en el precio para comprar barato</Badge>
        )}
        <small className="fine-print">
          Actualizado hace {Math.max(1, minutos)} min · se refresca cada 10 min
        </small>
      </CardContent>
    </Card>
  )
}

/** Anillo de progreso: muestra un porcentaje de 0 a 1. */
function Anillo({ valor, etiqueta }: { valor: number; etiqueta: string }) {
  const radio = 22
  const circunferencia = 2 * Math.PI * radio
  const lleno = Math.min(1, Math.max(0, valor)) * circunferencia
  return (
    <span className="anillo" role="img" aria-label={etiqueta}>
      <svg viewBox="0 0 52 52" aria-hidden="true">
        <circle cx="26" cy="26" r={radio} className="anillo-pista" />
        <circle
          cx="26"
          cy="26"
          r={radio}
          className="anillo-relleno"
          strokeDasharray={`${lleno} ${circunferencia}`}
        />
      </svg>
      <b>{Math.round(valor * 100)}%</b>
    </span>
  )
}

const REGION: Record<string, string> = {
  "Futuros ES": "US",
  "Rend. Tesoro 10a": "US",
  VOO: "US",
  VIX: "US",
  "Euro Stoxx 50": "EU",
  DAX: "DE",
  "FTSE 100": "UK",
  "Nikkei 225": "JP",
  "Hang Seng": "HK",
}

const NOMBRES_MERCADO: Record<string, [string, string]> = {
  "Futuros ES": ["Futuros S&P 500", "EE. UU., operan de noche"],
  "Euro Stoxx 50": ["Europa", "Euro Stoxx 50"],
  "Nikkei 225": ["Japón", "Nikkei 225"],
  DAX: ["Alemania", "DAX"],
  "Rend. Tesoro 10a": ["Bono EE. UU. 10 años", "Si la tasa sube, suele pesar sobre la bolsa"],
}

function nombreMercado(nombre: string): [string, string | undefined] {
  return NOMBRES_MERCADO[nombre] ?? [nombre, undefined]
}

function esFinDeSemanaNuevaYork(ahora: Date) {
  const dia = parteNuevaYork(ahora, "weekday")
  return dia === "Sat" || dia === "Sun"
}

function fechaDeSenal(fecha: string) {
  return primeraMayuscula(fechaLarga.format(new Date(fecha + "T14:00:00Z")))
}

function horaLimaDeLaSenal(ahora: Date) {
  const partes = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", {
      timeZone: "America/New_York",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    })
      .formatToParts(ahora)
      .map((parte) => [parte.type, parte.value]),
  )
  const base = new Date(
    Date.UTC(Number(partes.year), Number(partes.month) - 1, Number(partes.day), 9, 20),
  )
  const enNuevaYork = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", {
      timeZone: "America/New_York",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
    })
      .formatToParts(base)
      .map((parte) => [parte.type, parte.value]),
  )
  const comoUtc = Date.UTC(
    Number(enNuevaYork.year),
    Number(enNuevaYork.month) - 1,
    Number(enNuevaYork.day),
    Number(enNuevaYork.hour),
    Number(enNuevaYork.minute),
  )
  const objetivo = new Date(base.getTime() - (comoUtc - base.getTime()))
  return new Intl.DateTimeFormat("es-PE", {
    timeZone: "America/Lima",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  }).format(objetivo)
}

function horaNuevaYork(fecha: string) {
  return new Intl.DateTimeFormat("es-PE", {
    timeZone: "America/New_York",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  }).format(new Date(fecha))
}

const LINEA_DECORATIVA: Record<string, string> = {
  alza: "M0 104 C40 96 60 100 90 84 S140 70 170 62 S230 40 260 30 S300 14 320 8",
  baja: "M0 14 C40 20 60 18 90 34 S140 48 170 58 S230 80 260 90 S300 104 320 110",
  neutral: "M0 66 C40 56 70 74 110 62 S170 52 200 64 S270 74 320 60",
}

const DIRECCION_SIMPLE: Record<string, string> = {
  alza: "Sube",
  baja: "Baja",
  neutral: "Sin señal",
}

export function Hoy({
  datos,
  explicacion,
  noticias = [],
  alVerNoticias,
}: {
  datos: HoyDatos
  explicacion: ExplicacionDatos
  noticias?: NoticiaDatos[]
  alVerNoticias?: () => void
}) {
  const p = datos.premarket
  const signalClass =
    p.direccion === "alza"
      ? "signal-alza"
      : p.direccion === "baja"
        ? "signal-baja"
        : "signal-neutral"
  const frase =
    p.direccion === "alza"
      ? "Probablemente SUBA"
      : p.direccion === "baja"
        ? "Probablemente BAJE"
        : "Sin señal clara"
  const mercados = datos.mercados.filter(
    (mercado) => !(datos.activo === "ES=F" && mercado.nombre === "Futuros ES"),
  )
  const manana = datos.nocturna
  const ideaManana =
    manana.direccion === "neutral"
      ? "Sin señal clara: de noche el modelo no sabe más que una moneda. La señal buena sale a las 9:20 a. m."
      : "Primera idea para mañana: probablemente " +
        (manana.direccion === "alza" ? "suba" : "baje") +
        "."
  const [ahora] = useState(() => Date.now())
  const fechaActual = new Date(ahora)
  const estadoHoy = estadoSenal(p.fecha, fechaActual)
  const finDeSemana = esFinDeSemanaNuevaYork(fechaActual)
  const animo = animoDelDia(noticias, ahora)
  const noticiasImportantes = noticias
    .filter((noticia) => {
      const publicadaEn = new Date(noticia.publicadaEn).getTime()
      return (
        noticia.importancia === 3 && publicadaEn >= ahora - 24 * 60 * 60_000 && publicadaEn <= ahora
      )
    })
    .sort((a, b) => new Date(b.publicadaEn).getTime() - new Date(a.publicadaEn).getTime())
  const noticiasDestacadas = noticiasImportantes.slice(0, 3)
  const rangoEsFuturo =
    !!datos.rango &&
    claveDiaNuevaYork(datos.rango.fecha + "T12:00:00Z") >
      claveDiaNuevaYork(new Date(ahora).toISOString())
  const enVivo =
    datos.activo === "VOO" &&
    datos.enVivo &&
    esPrecioEnVivoVisible(datos.enVivo.capturadoEn, new Date(ahora))
      ? datos.enVivo
      : undefined
  const cierreAnterior = datos.cierreAnterior ?? enVivo?.cierreAnterior
  const resumen = resumenDelDia({
    activo: datos.activo,
    prediccion: p,
    estadoSenal: estadoHoy,
    rango: datos.rango,
    cierreAnterior,
    animo: animo.inclinacion,
  })
  const objetivoFuturo = claveDiaNuevaYork(p.fecha + "T14:00:00Z") > claveDiaNuevaYork(fechaActual)
  const pregunta =
    datos.activo === "VOO"
      ? `¿Cómo abrirá VOO ${objetivoFuturo ? "mañana" : "hoy"}?`
      : `¿Cómo abrirán los futuros del S&P 500 ${objetivoFuturo ? "mañana" : "hoy"}?`
  const textoAviso = finDeSemana
    ? `La bolsa está cerrada hoy. Ves la señal del ${fechaDeSenal(p.fecha).toLowerCase()}.`
    : estadoHoy === "pendiente"
      ? `La señal de hoy sale a las 9:20 a. m. de Nueva York (${horaLimaDeLaSenal(fechaActual)} en Lima). Mientras tanto ves la del ${fechaDeSenal(p.fecha).toLowerCase()}.`
      : `Hoy no salió la señal. Ves la del ${fechaDeSenal(p.fecha).toLowerCase()}.`

  return (
    <section aria-labelledby="titulo-hoy">
      <h1 id="titulo-hoy">Hoy</h1>
      <p className="subtle">
        {primeraMayuscula(fechaLarga.format(fechaActual))} · Apertura de las 9:30 a. m. (Nueva York)
      </p>
      {(estadoHoy !== "al-dia" || finDeSemana) && (
        <p className={"stale-signal " + (finDeSemana ? "faltante" : estadoHoy)} role="status">
          {textoAviso}
        </p>
      )}
      <Card className="summary-card">
        <CardHeader>
          <CardTitle>En resumen</CardTitle>
        </CardHeader>
        <CardContent>
          <ul>
            {resumen.map((fraseResumen) => (
              <li key={fraseResumen}>{fraseResumen}</li>
            ))}
          </ul>
        </CardContent>
      </Card>
      <Card className={"signal-card " + signalClass}>
        <svg
          className="signal-art"
          viewBox="0 0 320 120"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <path d={LINEA_DECORATIVA[p.direccion] ?? LINEA_DECORATIVA.neutral} />
        </svg>
        <CardHeader>
          <span className="signal-kicker">
            {pregunta}{" "}
            <Ayuda titulo={datos.activo === "VOO" ? "VOO y la apertura" : "futuros y la apertura"}>
              {datos.activo === "VOO"
                ? "VOO es un fondo que sigue a las 500 empresas más grandes de EE. UU. (el S&P 500). "
                : "Los futuros son contratos que se negocian casi todo el día y adelantan hacia dónde irá la bolsa. "}
              La apertura es el primer precio del día, a las 9:30 a. m. de Nueva York.
            </Ayuda>
          </span>
          <CardTitle className="signal-direction">
            <span className="signal-arrow" aria-hidden="true">
              {p.direccion === "alza" ? (
                <ArrowUpRight size={30} strokeWidth={2.6} />
              ) : p.direccion === "baja" ? (
                <ArrowDownRight size={30} strokeWidth={2.6} />
              ) : (
                <Minus size={30} strokeWidth={2.6} />
              )}
            </span>
            {frase}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {p.direccion === "neutral" ? (
            <p className="movement">
              Sin señal clara: de noche el modelo no sabe más que una moneda. La señal buena sale a
              las 9:20 a. m.
            </p>
          ) : (
            <>
              {cierreAnterior !== undefined && (
                <p className="range-note">
                  Comparado con el cierre de ayer ({monedaDos.format(cierreAnterior)}).
                </p>
              )}
              <p className="movement">
                Lo más probable: abrir entre{" "}
                {cierreAnterior === undefined
                  ? conSigno(p.rangoBajoPct)
                  : monedaDos.format(cierreAnterior * (1 + p.rangoBajoPct / 100))}{" "}
                y{" "}
                {cierreAnterior === undefined
                  ? conSigno(p.rangoAltoPct)
                  : monedaDos.format(cierreAnterior * (1 + p.rangoAltoPct / 100))}
              </p>
              <Rango bajo={p.rangoBajoPct} alto={p.rangoAltoPct} cierreAnterior={cierreAnterior} />
              <p className="range-note">
                Entre {conSigno(p.rangoBajoPct)} y {conSigno(p.rangoAltoPct)}. En 8 de cada 10 días
                la apertura quedó dentro de este rango.
              </p>
            </>
          )}
          <div className="confidence">
            <Anillo
              valor={datos.aciertoHistorico}
              etiqueta={`Acierto histórico ${Math.round(datos.aciertoHistorico * 100)} %`}
            />
            <p>
              Acertó <b>{Math.round(datos.aciertoHistorico * 10)} de cada 10 días</b> en las
              pruebas.
            </p>
          </div>
          <details className="historical explanation-details">
            <summary>¿Por qué?</summary>
            <p className="copy">
              {explicacion.texto
                .replace(/futuros ES/g, "futuros del S&P 500")
                // El acierto ya se muestra arriba: no repetirlo.
                .replace(
                  /\s*Históricamente la apertura siguió a los futuros el [\d.,]+ ?% de las veces\./,
                  "",
                )}
            </p>
            {explicacion.factores.length > 0 && (
              <div className="details-section">
                <b>Factores que más pesaron</b>
                {explicacion.factores.map((factor) => (
                  <div className="factor" key={factor.nombre}>
                    <div>
                      <span>{factor.nombre}</span>
                      <b className={factor.peso >= 0 ? "positive" : "negative"}>
                        {factor.peso >= 0 ? "+" : ""}
                        {numero.format(factor.peso * 100)} pp
                      </b>
                    </div>
                    <Progress
                      value={Math.abs(factor.peso) * 100}
                      className={factor.peso < 0 ? "negative-progress" : ""}
                    />
                  </div>
                ))}
              </div>
            )}
            {explicacion.noticias.length > 0 && (
              <div className="details-section">
                <b>Noticias relacionadas</b>
                {explicacion.noticias.map((noticia) => (
                  <a className="news" href={noticia.url} key={noticia.titulo}>
                    <span>
                      <b>{noticia.titulo}</b>
                      <small>{noticia.fuente}</small>
                    </span>
                    <ExternalLink size={16} />
                  </a>
                ))}
              </div>
            )}
          </details>
          <p className="calculated">
            {p.generadaEn
              ? `Calculado a las ${horaNuevaYork(p.generadaEn)} (Nueva York).`
              : "Hora de cálculo no disponible."}
          </p>
        </CardContent>
      </Card>
      {enVivo && (
        <TarjetaEnVivo datos={enVivo} senal={p} rango={datos.rango} ahora={new Date(ahora)} />
      )}
      {datos.rango && (
        <TarjetaRangoDia rango={datos.rango} futuro={rangoEsFuturo} precioActual={enVivo?.precio} />
      )}
      <div className="section-heading">
        <h2>Lo que está pasando</h2>
      </div>
      <Card className="important-news-card">
        <CardHeader>
          <CardTitle className="important-news-title">
            <AlertTriangle size={17} aria-hidden="true" /> {noticiasImportantes.length} noticia
            {noticiasImportantes.length === 1 ? "" : "s"} importante
            {noticiasImportantes.length === 1 ? "" : "s"} hoy
          </CardTitle>
        </CardHeader>
        <CardContent>
          {noticiasDestacadas.length === 0 ? (
            <p className="important-news-empty">
              Sin noticias importantes en las últimas 24 horas.
            </p>
          ) : (
            <div className="important-news-list">
              {noticiasDestacadas.map((noticia) => {
                const impacto = IMPACTO[noticia.impacto ?? "neutral"]
                return (
                  <div className="important-news-row" key={noticia.id}>
                    <span
                      className={"important-news-impact impact-" + (noticia.impacto ?? "neutral")}
                      aria-hidden="true"
                    >
                      <impacto.Icono size={18} strokeWidth={2.4} />
                    </span>
                    <div>
                      <p className="important-news-copy">{noticia.resumen ?? noticia.titulo}</p>
                      <small>{impacto.titulo}</small>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
          <Button variant="link" onClick={alVerNoticias}>
            Ver todas las noticias →
          </Button>
        </CardContent>
      </Card>
      {mercados.length > 0 && (
        <>
          <div className="section-heading">
            <h2>
              Mercados del mundo{" "}
              <Ayuda titulo="mercados">
                Si estos suben antes de la apertura, VOO suele abrir arriba.
              </Ayuda>
            </h2>
          </div>
          <p className="subtle market-intro">
            Si estos suben antes de la apertura, VOO suele abrir arriba.
          </p>
          <Card className="market-card">
            <CardContent>
              {mercados.map((mercado) => (
                <div className="market-row" key={mercado.nombre}>
                  <span className="market-name">
                    <i className="region" aria-hidden="true">
                      {REGION[mercado.nombre] ?? "··"}
                    </i>
                    <span className="market-label">
                      {nombreMercado(mercado.nombre)[0]}
                      {nombreMercado(mercado.nombre)[1] && (
                        <small>{nombreMercado(mercado.nombre)[1]}</small>
                      )}
                    </span>
                  </span>
                  <span className="market-value">
                    {mercado.valor} <Variacion value={mercado.variacion} />
                  </span>
                </div>
              ))}
            </CardContent>
          </Card>
        </>
      )}
      <div className="section-heading">
        <h2>Para mañana</h2>
      </div>
      <Card className="neutral-card">
        <CardContent>
          <span className="tomorrow-icon" aria-hidden="true">
            <MoonStar size={18} />
          </span>
          <div>
            <strong>Mañana</strong>
            <span>{ideaManana}</span>
          </div>
        </CardContent>
      </Card>
      <p className="legal">
        <Info size={15} /> Esto no es asesoría financiera.
      </p>
    </section>
  )
}

export function Resultados({
  historial,
  simulacion,
}: {
  historial: HistorialDatos
  simulacion: SimulacionDatos
}) {
  const total =
    historial.metricas.find((metrica) => metrica.etiqueta === "Total") ?? historial.metricas.at(-1)
  const evaluados = historial.dias.filter((dia) => dia.acerto !== null)
  const sinSenal = historial.dias.length - evaluados.length
  const dias = total?.dias ?? evaluados.length
  const tasaAcierto =
    total?.acierto ?? (dias ? evaluados.filter((dia) => dia.acerto).length / dias : 0)
  const aciertos = Math.round(tasaAcierto * dias)
  const siempreSube = historial.lineasBase.find((linea) => /siempre.*alza/i.test(linea.nombre))
  const senal = historial.lineasBase.find((linea) => /señal/i.test(linea.nombre))
  const corto =
    dias > 7
      ? historial.metricas.filter((m) => m.etiqueta === "7 días" || m.etiqueta === "30 días")
      : []
  const ultimoMantener = simulacion.evolucion.at(-1)?.mantener
  return (
    <section aria-labelledby="titulo-resultados">
      <h1 id="titulo-resultados">Resultados</h1>
      <p className="subtle">Cómo le fue a la señal de verdad, día a día.</p>
      <Card className="results-summary">
        <CardContent>
          <div className="results-head">
            <Anillo
              valor={tasaAcierto}
              etiqueta={`Acierto real ${Math.round(tasaAcierto * 100)} %`}
            />
            <div>
              <strong>
                Acertó {aciertos} de {dias} {dias === 1 ? "día" : "días"}
              </strong>
              <span className="subtle">Comparado con la apertura real de cada día.</span>
            </div>
          </div>
          {sinSenal > 0 && (
            <p className="fine-print">
              {`(${sinSenal} ${sinSenal === 1 ? "día sin señal no cuenta" : "días sin señal no cuentan"})`}
            </p>
          )}
          {dias < 20 && (
            <p className="fine-print">
              Todavía hay pocos días: el número se irá haciendo más confiable.
            </p>
          )}
          {senal && (
            <div className="comparison">
              <span>Esta señal, probada con años de datos</span>
              <b>{porcentaje.format(senal.acierto)}</b>
            </div>
          )}
          {siempreSube && (
            <div className="comparison">
              <span>Si siempre dijeras &apos;sube&apos;</span>
              <b>{porcentaje.format(siempreSube.acierto)}</b>
            </div>
          )}
          {corto.length > 0 && (
            <p className="fine-print">
              También:{" "}
              {corto.map((m) => m.etiqueta + " " + porcentaje.format(m.acierto)).join(" · ")}
            </p>
          )}
        </CardContent>
      </Card>
      <h2>Día a día</h2>
      <Card>
        <CardContent>
          {historial.dias.length === 0 ? (
            <p className="subtle vacio">Aún no hay días cerrados.</p>
          ) : (
            historial.dias.map((dia) => {
              const resultado = valorPorcentaje(dia.resultado)
              const abrio = formatearVariacion(resultado)
              const evaluada = dia.acerto !== null
              return (
                <div className="day-row" key={dia.fecha}>
                  <span className="day-date">
                    {fechaCorta.format(new Date(dia.fecha + "T00:00:00Z"))}
                  </span>
                  <span className="day-said">
                    Dijo <b>{DIRECCION_SIMPLE[dia.direccion.toLowerCase()] ?? dia.direccion}</b>
                  </span>
                  <span className={"day-open " + (resultado < 0 ? "negative" : "positive")}>
                    {abrio}
                  </span>
                  <span
                    className={"day-check " + (!evaluada ? "neutral" : dia.acerto ? "ok" : "ko")}
                    aria-label={
                      !evaluada ? "Sin señal: no se evalúa" : dia.acerto ? "Acertó" : "Falló"
                    }
                  >
                    {!evaluada ? "—" : dia.acerto ? "✓" : "✗"}
                  </span>
                </div>
              )
            })
          )}
        </CardContent>
      </Card>
      <h2>Si hubieras seguido la señal</h2>
      <Card>
        <CardContent>
          {simulacion.operaciones.length === 0 ? (
            <p className="subtle vacio">
              La simulación empieza con la próxima señal. Es dinero ficticio: no se opera nada real.
            </p>
          ) : (
            <>
              <p className="simulation-value">
                Con $10 000 ficticios hoy tendrías {moneda.format(simulacion.valorActual)}
              </p>
              {ultimoMantener !== undefined && (
                <p className="subtle">Comprando y sin tocar: {moneda.format(ultimoMantener)}</p>
              )}
              {simulacion.evolucion.length >= 2 && (
                <div
                  className="chart"
                  role="img"
                  aria-label="Gráfico de evolución de la simulación"
                >
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={simulacion.evolucion}>
                      <defs>
                        <linearGradient id="carteraGradient" x1="0" x2="0" y1="0" y2="1">
                          <stop offset="0%" stopColor="#34c759" stopOpacity={0.35} />
                          <stop offset="100%" stopColor="#34c759" stopOpacity={0} />
                        </linearGradient>
                        <linearGradient id="mantenerGradient" x1="0" x2="0" y1="0" y2="1">
                          <stop offset="0%" stopColor="#8e8e93" stopOpacity={0.12} />
                          <stop offset="100%" stopColor="#8e8e93" stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid vertical={false} stroke="rgba(128,128,128,.2)" />
                      <XAxis
                        dataKey="fecha"
                        axisLine={false}
                        tickLine={false}
                        tick={{ fill: "#8e8e93", fontSize: 11 }}
                      />
                      <YAxis
                        domain={([minimo, maximo]) => [
                          Number(minimo) * 0.99,
                          Number(maximo) * 1.01,
                        ]}
                        width={52}
                        axisLine={false}
                        tickLine={false}
                        tick={{ fill: "#8e8e93", fontSize: 11 }}
                        tickFormatter={(valor) => monedaCompacta.format(Number(valor))}
                      />
                      <Tooltip
                        formatter={(valor) => moneda.format(Number(valor))}
                        contentStyle={{
                          background: "var(--fondo-tarjeta)",
                          border: "none",
                          borderRadius: 10,
                        }}
                      />
                      <Legend />
                      <Area
                        type="monotone"
                        dataKey="cartera"
                        name="Señal"
                        stroke="#34c759"
                        fill="url(#carteraGradient)"
                      />
                      <Area
                        type="monotone"
                        dataKey="mantener"
                        name="Sin tocar"
                        stroke="#8e8e93"
                        fill="url(#mantenerGradient)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}
              <details className="historical operations-details">
                <summary>Ver operaciones</summary>
                {simulacion.operaciones.map((op) => (
                  <div className="operation" key={op.fecha + "-" + op.accion}>
                    <span>
                      <b>{op.accion}</b>
                      <small>{op.fecha}</small>
                    </span>
                    <b className={op.ganancia >= 0 ? "positive" : "negative"}>
                      {op.ganancia >= 0 ? "+" : ""}
                      {moneda.format(op.ganancia)}
                    </b>
                  </div>
                ))}
              </details>
            </>
          )}
        </CardContent>
      </Card>
    </section>
  )
}

function etiquetaAgenda(fecha: string) {
  const hoy = claveDiaNuevaYork(new Date().toISOString())
  const manana = claveDiaNuevaYork(new Date(Date.now() + 86_400_000).toISOString())
  const dia = claveDiaNuevaYork(fecha)
  if (dia === hoy) return "Hoy"
  if (dia === manana) return "Mañana"
  const partes = new Intl.DateTimeFormat("es-PE", {
    weekday: "long",
    day: "numeric",
    month: "short",
    timeZone: "America/New_York",
  }).formatToParts(new Date(fecha))
  const valor = (tipo: string) => partes.find((parte) => parte.type === tipo)?.value ?? ""
  const mes = valor("month")
  return `${primeraMayuscula(valor("weekday"))} ${valor("day")} ${
    mes.endsWith(".") ? mes : `${mes}.`
  }`
}

function mensajeAgendaVacia(rango: "hoy" | "semana", siguiente?: EventoEconomico): string {
  const dias = rango === "hoy" ? 3 : 7
  if (!siguiente) return `No hay anuncios importantes en los próximos ${dias} días.`
  const hora = formatoHoras(siguiente.fechaHora)
  return `No hay anuncios importantes en los próximos ${dias} días. El siguiente es el ${etiquetaAgenda(siguiente.fechaHora)} a las ${hora.et} de Nueva York: ${siguiente.nombre}.`
}

export function Agenda({
  eventos,
  rango,
  setRango,
}: {
  eventos: EventoEconomico[]
  rango: "hoy" | "semana"
  setRango: (r: "hoy" | "semana") => void
}) {
  const importancia = (valor: number) => (valor >= 3 ? "Alta" : valor === 2 ? "Media" : "Baja")
  const eventosDelPeriodo = eventos.filter((evento) => !evento.fueraDelPeriodo)
  const siguiente = eventos.find((evento) => evento.fueraDelPeriodo)
  const eventosPorDia = eventosDelPeriodo.reduce<Map<string, EventoEconomico[]>>(
    (grupos, evento) => {
      const dia = claveDiaNuevaYork(evento.fechaHora)
      grupos.set(dia, [...(grupos.get(dia) ?? []), evento])
      return grupos
    },
    new Map(),
  )
  return (
    <section aria-labelledby="titulo-agenda">
      <h1 id="titulo-agenda">Agenda</h1>
      <p className="subtle">
        Anuncios económicos que suelen mover la bolsa. Horas de Nueva York y Lima.
      </p>
      <Tabs value={rango} onValueChange={(valor) => setRango(valor as "hoy" | "semana")}>
        <TabsList>
          <TabsTrigger value="hoy">Próximos 3 días</TabsTrigger>
          <TabsTrigger value="semana">Próximos 7 días</TabsTrigger>
        </TabsList>
      </Tabs>
      {eventosDelPeriodo.length === 0 ? (
        <p className="subtle vacio agenda-empty">{mensajeAgendaVacia(rango, siguiente)}</p>
      ) : (
        <div className="agenda-days">
          {[...eventosPorDia.values()].map((grupo) => (
            <div className="agenda-day" key={claveDiaNuevaYork(grupo[0].fechaHora)}>
              <h2>{etiquetaAgenda(grupo[0].fechaHora)}</h2>
              <Card>
                <CardContent className="event-day-card">
                  {grupo.map((evento) => {
                    const horas = formatoHoras(evento.fechaHora)
                    return (
                      <div className="event-row" key={evento.id}>
                        <div className="event-times">
                          <time dateTime={evento.fechaHora}>{horas.et} NY</time>
                          <span>{horas.lima} Lima</span>
                        </div>
                        <div className="event-copy">
                          <b>{evento.nombre}</b>
                          {evento.previsto && <small>Previsto: {evento.previsto}</small>}
                        </div>
                        <Badge className={"importance-pill i-" + evento.importancia}>
                          {importancia(evento.importancia)}
                        </Badge>
                      </div>
                    )
                  })}
                </CardContent>
              </Card>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}

function textoPublicado(fecha: string) {
  const diferencia = Math.max(0, Date.now() - new Date(fecha).getTime())
  const minutos = Math.floor(diferencia / 60_000)
  if (minutos < 60) return `hace ${Math.max(1, minutos)} min`
  const horas = Math.floor(minutos / 60)
  if (horas <= 24) return `hace ${horas} h`
  return fechaCorta.format(new Date(fecha))
}

function etiquetaDia(fecha: string) {
  const fechaNoticia = new Date(fecha)
  const hoy = new Date()
  const inicio = (valor: Date) =>
    new Date(valor.getFullYear(), valor.getMonth(), valor.getDate()).getTime()
  const dias = Math.round((inicio(hoy) - inicio(fechaNoticia)) / 86_400_000)
  if (dias === 0) return "Hoy"
  if (dias === 1) return "Ayer"
  return fechaCorta.format(fechaNoticia)
}

/** El análisis ya trae "Positiva para la bolsa: …"; esa etiqueta se muestra arriba, no se repite. */
export function sinEtiqueta(analisis: string) {
  const texto = analisis.replace(
    /^(?:(?:positiva|negativa) para la bolsa|efecto incierto)\s*:\s*/i,
    "",
  )
  return texto.charAt(0).toUpperCase() + texto.slice(1)
}

const IMPACTO = {
  sube: { titulo: "Positiva para la bolsa", Icono: TrendingUp },
  baja: { titulo: "Negativa para la bolsa", Icono: TrendingDown },
  neutral: { titulo: "Efecto incierto", Icono: Minus },
} as const

export function Noticias({ noticias }: { noticias: NoticiaDatos[] }) {
  const [filtro, setFiltro] = useState<"importantes" | "todas">("importantes")
  const [ahora] = useState(() => Date.now())
  const animo = animoDelDia(noticias, ahora)
  const filtradas =
    filtro === "importantes" ? noticias.filter((noticia) => noticia.importancia === 3) : noticias
  const porDia = filtradas.reduce<Map<string, NoticiaDatos[]>>((grupos, noticia) => {
    const dia = etiquetaDia(noticia.publicadaEn)
    grupos.set(dia, [...(grupos.get(dia) ?? []), noticia])
    return grupos
  }, new Map())
  return (
    <section aria-labelledby="titulo-noticias">
      <h1 id="titulo-noticias">Noticias</h1>
      <p className="subtle">Lo que puede mover la bolsa, resumido en simple.</p>
      <Card className="mood-card">
        <CardHeader>
          <CardTitle>Ánimo del día</CardTitle>
        </CardHeader>
        <CardContent>
          <p className={"mood-message mood-" + animo.inclinacion}>
            {animo.inclinacion === "alza"
              ? "Las noticias inclinan al alza"
              : animo.inclinacion === "baja"
                ? "Las noticias inclinan a la baja"
                : animo.inclinacion === "mixto"
                  ? "Noticias mixtas: sin dirección clara"
                  : "Aún no hay noticias de hoy"}
          </p>
          <div
            className="mood-bar"
            role="img"
            aria-label={`${animo.positivas} positivas, ${animo.inciertas} inciertas y ${animo.negativas} negativas`}
          >
            {animo.total > 0 && (
              <>
                <span
                  className="mood-positive"
                  style={{ width: `${(animo.positivas / animo.total) * 100}%` }}
                />
                <span
                  className="mood-neutral"
                  style={{ width: `${(animo.inciertas / animo.total) * 100}%` }}
                />
                <span
                  className="mood-negative"
                  style={{ width: `${(animo.negativas / animo.total) * 100}%` }}
                />
              </>
            )}
          </div>
          <p className="mood-legend">
            {animo.positivas} positiva{animo.positivas === 1 ? "" : "s"} · {animo.inciertas}{" "}
            incierta
            {animo.inciertas === 1 ? "" : "s"} · {animo.negativas} negativa
            {animo.negativas === 1 ? "" : "s"}
          </p>
          <small className="mood-note">Las importantes pesan más. No es una predicción.</small>
        </CardContent>
      </Card>
      <Tabs value={filtro} onValueChange={(valor) => setFiltro(valor as "importantes" | "todas")}>
        <TabsList>
          <TabsTrigger value="importantes">Importantes</TabsTrigger>
          <TabsTrigger value="todas">Todas</TabsTrigger>
        </TabsList>
      </Tabs>
      {filtradas.length === 0 ? (
        <Card className="news-empty">
          <CardContent>
            <p>No hubo noticias de alto impacto en los últimos 3 días.</p>
            <Button variant="link" onClick={() => setFiltro("todas")}>
              Ver todas
            </Button>
          </CardContent>
        </Card>
      ) : (
        [...porDia.entries()].map(([dia, grupo]) => (
          <div className="news-day" key={dia}>
            <h2>{dia}</h2>
            <div className="news-list">
              {grupo.map((noticia) => {
                const impacto = IMPACTO[noticia.impacto ?? "neutral"]
                return (
                  <a
                    className={"news-card impact-" + (noticia.impacto ?? "neutral")}
                    href={noticia.url}
                    key={noticia.id}
                    target="_blank"
                    rel="noopener"
                  >
                    <span className="news-impact-row">
                      <span className="news-impact-icon" aria-hidden="true">
                        <impacto.Icono size={15} strokeWidth={2.4} />
                      </span>
                      <b>{impacto.titulo}</b>
                      {noticia.importancia === 3 && <span className="news-hot">Importante</span>}
                    </span>
                    <span className="news-title">{noticia.resumen ?? noticia.titulo}</span>
                    {noticia.analisis && (
                      <span className="news-why">
                        <small>Cómo podría afectar</small>
                        {sinEtiqueta(noticia.analisis)}
                      </span>
                    )}
                    <span className="news-foot">
                      <span>
                        {noticia.fuente} · {textoPublicado(noticia.publicadaEn)}
                      </span>
                      <span className="news-read">
                        Leer <ExternalLink size={13} />
                      </span>
                    </span>
                  </a>
                )
              })}
            </div>
          </div>
        ))
      )}
    </section>
  )
}

const nombresTarea: Record<string, string> = {
  "prediccion-premarket": "Señal de la mañana",
  "prediccion-nocturna": "Idea para mañana",
  Premarket: "Señal de la mañana",
  "Paper trading": "Simulación",
  resultado: "Resultado de la apertura",
  "paper-trading": "Simulación",
  calendario: "Agenda",
}

function AlertasPrecio({
  estadoAviso,
  activar,
}: {
  estadoAviso: EstadoAvisos
  activar: () => Promise<void>
}) {
  const [alertas, setAlertas] = useState<AlertaPrecio[]>([])
  const [tipo, setTipo] = useState<TipoAlerta>("bajo")
  const [umbral, setUmbral] = useState("")
  const [error, setError] = useState("")
  const [cargando, setCargando] = useState(false)
  const recargar = async () => {
    try {
      setAlertas(await listarAlertas())
      setError("")
    } catch (causa) {
      setError(causa instanceof Error ? causa.message : "No se pudieron cargar las alertas.")
    }
  }
  useEffect(() => {
    if (estadoAviso === "activos") {
      void listarAlertas()
        .then((nuevasAlertas) => {
          setAlertas(nuevasAlertas)
          setError("")
        })
        .catch((causa: unknown) =>
          setError(causa instanceof Error ? causa.message : "No se pudieron cargar las alertas."),
        )
    }
  }, [estadoAviso])
  const agregar = async () => {
    const valor = Number(umbral)
    if (tipo !== "compra" && (!Number.isFinite(valor) || valor <= 0)) {
      setError("Escribe un valor mayor que cero.")
      return
    }
    setCargando(true)
    try {
      await guardarAlerta(tipo, tipo === "compra" ? undefined : valor)
      setUmbral("")
      await recargar()
    } catch (causa) {
      setError(causa instanceof Error ? causa.message : "No se pudo guardar la alerta.")
    } finally {
      setCargando(false)
    }
  }
  const alternarCompra = async (activa: boolean) => {
    const compra = alertas.find((alerta) => alerta.tipo === "compra")
    try {
      if (activa && !compra) await guardarAlerta("compra")
      if (!activa && compra) await borrarAlerta(compra.id)
      await recargar()
    } catch (causa) {
      setError(causa instanceof Error ? causa.message : "No se pudo cambiar la alerta.")
    }
  }
  return (
    <>
      <div className="section-heading">
        <h2>Alertas de precio</h2>
      </div>
      {estadoAviso !== "activos" ? (
        <Card className="avisos-card">
          <CardContent>
            <p>Activa los avisos primero para recibir alertas de precio.</p>
            <Button onClick={() => void activar()}>Activar avisos</Button>
          </CardContent>
        </Card>
      ) : (
        <Card className="alertas-precio-card">
          <CardContent>
            <p className="fine-print">Se revisa cada 10 minutos con la bolsa abierta.</p>
            <label className="setting">
              <span>
                <b>Precio para comprar barato</b>
                <small>Avísame una vez al día si VOO llega al límite sugerido.</small>
              </span>
              <Switch
                checked={alertas.some((alerta) => alerta.tipo === "compra")}
                onCheckedChange={(activa) => void alternarCompra(activa)}
                aria-label="Precio para comprar barato"
              />
            </label>
            {alertas.length > 0 && (
              <div className="alertas-lista">
                {alertas.map((alerta) => (
                  <div className="setting" key={alerta.id}>
                    <span>{textoAlerta(alerta)}</span>
                    <Button
                      variant="ghost"
                      size="sm"
                      aria-label={`Borrar ${textoAlerta(alerta)}`}
                      onClick={() =>
                        void borrarAlerta(alerta.id)
                          .then(recargar)
                          .catch((causa: unknown) =>
                            setError(
                              causa instanceof Error
                                ? causa.message
                                : "No se pudo borrar la alerta.",
                            ),
                          )
                      }
                    >
                      Borrar
                    </Button>
                  </div>
                ))}
              </div>
            )}
            <div className="alerta-formulario">
              <select
                value={tipo}
                onChange={(evento) => setTipo(evento.target.value as TipoAlerta)}
              >
                <option value="bajo">Si baja a</option>
                <option value="alto">Si sube a</option>
                <option value="movimiento">Si se mueve más de (%)</option>
                <option value="compra">Precio para comprar barato</option>
              </select>
              {tipo !== "compra" && (
                <input
                  aria-label="Valor de la alerta"
                  inputMode="decimal"
                  min="0.01"
                  onChange={(evento) => setUmbral(evento.target.value)}
                  placeholder={tipo === "movimiento" ? "2" : "600"}
                  step="0.01"
                  type="number"
                  value={umbral}
                />
              )}
              <Button disabled={cargando} onClick={() => void agregar()} size="sm">
                Agregar
              </Button>
            </div>
            {error && <p className="fine-print avisos-error">{error}</p>}
          </CardContent>
        </Card>
      )}
    </>
  )
}

export function Ajustes({
  datos,
  estado,
  alCambiar,
}: {
  datos: AjustesDatos
  estado?: EstadoPipeline
  alCambiar: (avisos: AjustesDatos["avisos"]) => void | Promise<void>
}) {
  const [avisos, setAvisos] = useState(datos.avisos)
  const [estadoAviso, setEstadoAviso] = useState<EstadoAvisos>("inactivos")
  const [errorAvisos, setErrorAvisos] = useState("")
  const [cambiandoAvisos, setCambiandoAvisos] = useState(false)
  useEffect(() => {
    void estadoAvisos()
      .then(setEstadoAviso)
      .catch(() => setEstadoAviso("no-soportado"))
  }, [])
  const actualizar = (clave: keyof typeof avisos, value: boolean) => {
    const siguiente = { ...avisos, [clave]: value }
    setAvisos(siguiente)
    void Promise.resolve(alCambiar(siguiente)).catch(() =>
      setErrorAvisos("No se pudieron guardar tus avisos. Inténtalo de nuevo."),
    )
    if (estadoAviso === "activos") {
      void actualizarAvisos(siguiente).catch(() =>
        setErrorAvisos("No se pudieron actualizar tus avisos. Inténtalo de nuevo."),
      )
    }
  }
  const activar = async () => {
    setCambiandoAvisos(true)
    setErrorAvisos("")
    try {
      await activarAvisos(avisos)
      setEstadoAviso(await estadoAvisos())
    } catch (cause) {
      setErrorAvisos(cause instanceof Error ? cause.message : "No se pudieron activar los avisos.")
      try {
        setEstadoAviso(await estadoAvisos())
      } catch {
        setEstadoAviso("no-soportado")
      }
    } finally {
      setCambiandoAvisos(false)
    }
  }
  const desactivar = async () => {
    setCambiandoAvisos(true)
    setErrorAvisos("")
    try {
      await desactivarAvisos()
      setEstadoAviso("inactivos")
    } catch {
      setErrorAvisos("No se pudieron desactivar los avisos. Inténtalo de nuevo.")
    } finally {
      setCambiandoAvisos(false)
    }
  }
  return (
    <section aria-labelledby="titulo-ajustes">
      <h1 id="titulo-ajustes">Ajustes</h1>
      <p className="subtle">Avisos y cómo funciona la app.</p>
      <div className="section-heading">
        <h2>Avisos</h2>
      </div>
      {estadoAviso === "inactivos" && (
        <Card className="avisos-card">
          <CardContent>
            <p>Recibe avisos cuando haya algo importante para ti.</p>
            <Button onClick={() => void activar()} disabled={cambiandoAvisos}>
              Activar avisos en este celular
            </Button>
          </CardContent>
        </Card>
      )}
      {estadoAviso === "ios-sin-instalar" && (
        <Card className="avisos-card">
          <CardContent>
            <strong>Para recibir avisos en iPhone:</strong>
            <ol>
              <li>
                Toca Compartir{" "}
                <Share
                  size={15}
                  className="icono-en-linea"
                  aria-label="(el cuadrado con flecha hacia arriba)"
                />{" "}
                abajo en Safari.
              </li>
              <li>Elige “Agregar a inicio”.</li>
              <li>Después abre Oráculo desde el ícono.</li>
            </ol>
          </CardContent>
        </Card>
      )}
      {estadoAviso === "bloqueado" && (
        <Card className="avisos-card">
          <CardContent>
            <p>
              Los avisos están bloqueados. Actívalos en Ajustes del celular → Notificaciones →
              Oráculo.
            </p>
          </CardContent>
        </Card>
      )}
      {estadoAviso === "activos" && (
        <Card className="avisos-card">
          <CardContent>
            <strong>✓ Avisos activos en este celular</strong>
            <Button
              variant="secondary"
              onClick={() => void desactivar()}
              disabled={cambiandoAvisos}
            >
              Desactivar
            </Button>
          </CardContent>
        </Card>
      )}
      {estadoAviso === "no-soportado" && (
        <Card className="avisos-card">
          <CardContent>
            <p>Los avisos todavía no están disponibles en este celular.</p>
          </CardContent>
        </Card>
      )}
      {errorAvisos && <p className="fine-print avisos-error">{errorAvisos}</p>}
      <Card>
        <CardContent>
          {(
            [
              ["noticias", "Noticias importantes", "Apenas sale algo que puede mover la bolsa"],
              ["premarket", "Señal de la mañana", "9:20 a. m. de Nueva York"],
              ["resultado", "Resultado de la apertura", "9:40 a. m. de Nueva York"],
              ["nocturna", "Idea para mañana", "4:45 p. m. de Nueva York"],
            ] as const
          ).map(([clave, titulo, detalle]) => (
            <label className="setting" key={clave}>
              <span>
                <b>{titulo}</b>
                <small>{detalle}</small>
              </span>
              <Switch
                checked={avisos[clave]}
                onCheckedChange={(valor) => actualizar(clave, valor)}
                aria-label={titulo}
              />
            </label>
          ))}
        </CardContent>
      </Card>
      <AlertasPrecio estadoAviso={estadoAviso} activar={activar} />
      <div className="section-heading">
        <h2>Sobre la app</h2>
      </div>
      <details className="info-details">
        <summary>¿Cómo funciona Oráculo Bursátil?</summary>
        <p>
          Predice si el VOO o los futuros del S&P 500 abrirán arriba o abajo de su cierre anterior.
        </p>
        <p>La señal sale de cuánto se movieron los futuros durante la noche.</p>
        <p>En 8 de cada 10 días parecidos, la apertura quedó dentro del rango mostrado.</p>
        <p>Esto no es asesoría financiera.</p>
      </details>
      {datos.rol === "admin" && estado && (
        <>
          <div className="section-heading">
            <h2>Estado del sistema</h2>
          </div>
          <details className="info-details">
            <summary>Ver estado</summary>
            {estado.tareas.map((tarea) => (
              <div className="pipeline" key={tarea.tarea + "-" + tarea.inicio}>
                <span>
                  <b>{nombresTarea[tarea.tarea] ?? tarea.tarea}</b>
                  <small>{formatoHoras(tarea.inicio).et} Nueva York</small>
                </span>
                <Badge variant={tarea.estado === "ok" ? "secondary" : "destructive"}>
                  {tarea.estado === "ok" ? "Bien" : "Falló"}
                </Badge>
              </div>
            ))}
          </details>
        </>
      )}
    </section>
  )
}

export function Cargando() {
  return (
    <div className="loading" aria-label="Cargando">
      <Skeleton />
      <Skeleton />
      <Skeleton />
    </div>
  )
}

export function ErrorDatos({ error }: { error: string }) {
  return (
    <Card className="error">
      <CardContent>
        <AlertTriangle />
        <div>
          <b>No se pudieron cargar los datos.</b>
          <p>{error}</p>
        </div>
      </CardContent>
    </Card>
  )
}
