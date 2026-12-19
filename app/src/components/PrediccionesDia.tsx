import type { ReactNode } from "react"
import { ArrowDownRight, ArrowUpRight, ExternalLink, Minus } from "lucide-react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Progress } from "@/components/ui/progress"
import type { ExplicacionDatos, HoyDatos, PrediccionCierre, UltimaSesionDatos } from "@/lib/datos"

const dinero = new Intl.NumberFormat("es-PE", {
  style: "currency",
  currency: "USD",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})
const numero = new Intl.NumberFormat("es-PE", { maximumFractionDigits: 2 })

function porcentaje(valor: number) {
  return `${valor > 0 ? "+" : valor < 0 ? "−" : ""}${numero.format(Math.abs(valor))} %`
}

function horaNuevaYork(fecha: string) {
  return new Intl.DateTimeFormat("es-PE", {
    timeZone: "America/New_York",
    hour: "numeric",
    minute: "2-digit",
    hour12: false,
  }).format(new Date(fecha))
}

function fechaTarjeta(fecha: string) {
  return new Intl.DateTimeFormat("es-PE", {
    timeZone: "America/New_York",
    weekday: "long",
    day: "numeric",
    month: "long",
  }).format(new Date(`${fecha}T16:00:00Z`))
}

function clase(direccion: "alza" | "baja" | "neutral") {
  return direccion === "alza"
    ? "signal-alza"
    : direccion === "baja"
      ? "signal-baja"
      : "signal-neutral"
}

function textoDireccion(direccion: "alza" | "baja" | "neutral") {
  return direccion === "alza"
    ? "Arriba de ayer"
    : direccion === "baja"
      ? "Abajo de ayer"
      : "Sin señal clara"
}

function Icono({ direccion }: { direccion: "alza" | "baja" | "neutral" }) {
  if (direccion === "alza") return <ArrowUpRight aria-hidden="true" size={25} />
  if (direccion === "baja") return <ArrowDownRight aria-hidden="true" size={25} />
  return <Minus aria-hidden="true" size={25} />
}

function neutral(momento: "nocturna" | "premarket" | "sesion", tipo: "apertura" | "cierre") {
  if (momento === "nocturna")
    return "Todavía es pronto. La señal sale a las 9:20 a. m. de Nueva York."
  if (tipo === "apertura")
    return "Los futuros casi no se movieron: puede abrir para cualquier lado."
  return "El movimiento de la mañana es muy pequeño para saber cómo termina el día."
}

type Senal = Pick<
  PrediccionCierre,
  | "momento"
  | "cierreAnterior"
  | "probAlza"
  | "direccion"
  | "aciertoBacktest"
  | "variacionEsperadaPct"
  | "rangoBajoPct"
  | "rangoAltoPct"
  | "generadaEn"
> & { variacionActualPct?: number; fecha: string; generadaEn: string }

function TarjetaPrediccion({
  titulo,
  hora,
  senal,
  tipo,
  detalle,
  ayuda,
  previa,
  terminada,
}: {
  titulo: string
  hora: string
  senal: Senal
  tipo: "apertura" | "cierre"
  detalle?: ReactNode
  ayuda?: ReactNode
  previa?: PrediccionCierre
  terminada?: boolean
}) {
  const confianza = Math.max(senal.probAlza, 1 - senal.probAlza)
  const esNeutral = senal.direccion === "neutral"
  // El cambio esperado sale de otro modelo: si contradice la flecha, confunde más de lo que ayuda.
  const coherente = senal.variacionEsperadaPct > 0 === (senal.direccion === "alza")
  const limite = (pct: number) =>
    senal.cierreAnterior > 0
      ? dinero.format(senal.cierreAnterior * (1 + pct / 100))
      : porcentaje(pct)
  const rango = `entre ${limite(senal.rangoBajoPct)} y ${limite(senal.rangoAltoPct)}`
  return (
    <Card className={`day-prediction-card ${clase(senal.direccion)}`}>
      <CardHeader>
        <div className="day-prediction-top">
          <p className="day-prediction-kicker">
            {titulo} {ayuda}
          </p>
          <small>{hora}</small>
        </div>
        <CardTitle className="day-prediction-direction">
          <Icono direccion={senal.direccion} />{" "}
          {senal.momento === "nocturna" ? "Señal pendiente" : textoDireccion(senal.direccion)}
        </CardTitle>
      </CardHeader>
      <CardContent>
        {esNeutral ? (
          <>
            <p className="day-prediction-neutral">{neutral(senal.momento, tipo)}</p>
            <p className="day-prediction-range">Lo normal: {rango}</p>
          </>
        ) : (
          <>
            {terminada ? (
              <p className="day-prediction-change">
                Terminó cerca de {porcentaje(senal.variacionActualPct ?? 0)}
              </p>
            ) : (
              coherente && (
                <p className="day-prediction-change">{porcentaje(senal.variacionEsperadaPct)}</p>
              )
            )}
            {!terminada && (
              <>
                <p className="day-prediction-range">Lo más probable: {rango}</p>
                <p className="day-prediction-confidence">
                  Confianza de hoy: {Math.round(confianza * 100)} %
                </p>
                <Progress value={confianza * 100} className="day-prediction-progress" />
                <small>
                  En pruebas, estas señales acertaron {Math.round(senal.aciertoBacktest * 100)} de
                  cada 100 veces.
                </small>
              </>
            )}
          </>
        )}
        {tipo === "cierre" && senal.momento === "sesion" && (
          <>
            <small>Actualizado a las {horaNuevaYork(senal.generadaEn)}.</small>
            {previa && (
              <small>
                Antes de abrir dijo:{" "}
                {previa.direccion === "alza"
                  ? "arriba"
                  : previa.direccion === "baja"
                    ? "abajo"
                    : "sin señal"}
                {previa.direccion === "neutral"
                  ? ""
                  : ` (${Math.round(Math.max(previa.probAlza, 1 - previa.probAlza) * 100)} %)`}
                .
              </small>
            )}
          </>
        )}
        {detalle}
      </CardContent>
    </Card>
  )
}

function fechaNuevaYork(fecha: Date) {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/New_York",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(fecha)
}

function horaEnNuevaYork(fecha: Date | string) {
  return Number(
    new Intl.DateTimeFormat("en-US", {
      timeZone: "America/New_York",
      hour: "2-digit",
      hourCycle: "h23",
    })
      .formatToParts(new Date(fecha))
      .find((parte) => parte.type === "hour")?.value,
  )
}

/** La sesión del día objetivo ya pasó de las 4:00 p. m. de Nueva York. */
function terminoSesion(ahora: Date, fecha: string) {
  const hoy = fechaNuevaYork(ahora)
  return fecha < hoy || (fecha === hoy && horaEnNuevaYork(ahora) >= 16)
}

const DICHO = { alza: "arriba", baja: "abajo", neutral: "sin señal" } as const

function FilaSesion({
  titulo,
  realPct,
  direccion,
  acerto,
}: {
  titulo: string
  realPct: number
  direccion?: "alza" | "baja" | "neutral"
  acerto: boolean | null
}) {
  return (
    <div className="last-session-row">
      <span>
        <b>{titulo}</b>
        <small>
          {direccion === undefined ? "Aún no se predecía" : `Se dijo: ${DICHO[direccion]}`}
        </small>
      </span>
      <span className="last-session-value">
        <b className={realPct >= 0 ? "positive" : "negative"}>{porcentaje(realPct)}</b>
        {acerto !== null && <small>{acerto ? "✓ Acertó" : "✗ Falló"}</small>}
      </span>
    </div>
  )
}

/** Compara lo que se dijo antes de abrir con lo que pasó de verdad. */
export function UltimaSesion({ sesion }: { sesion: UltimaSesionDatos }) {
  return (
    <section aria-labelledby="titulo-ultima-sesion">
      <div className="section-heading">
        <h2 id="titulo-ultima-sesion">Qué pasó el {fechaTarjeta(sesion.fecha)}</h2>
      </div>
      <Card className="last-session-card">
        <CardContent>
          <FilaSesion titulo="Abrió" {...sesion.apertura} />
          {sesion.cierre && <FilaSesion titulo="Cerró" {...sesion.cierre} />}
          <small className="fine-print">Frente al cierre del día anterior.</small>
        </CardContent>
      </Card>
    </section>
  )
}

/** Las dos respuestas del día, con la explicación completa de la apertura dentro de su tarjeta. */
export function PrediccionesDia({
  datos,
  explicacion,
  ahora,
  ayuda,
}: {
  datos: HoyDatos
  explicacion: ExplicacionDatos
  ahora: Date
  ayuda: (titulo: string, contenido: ReactNode) => ReactNode
}) {
  const apertura: Senal = {
    ...datos.premarket,
    generadaEn: datos.premarket.generadaEn ?? "",
    cierreAnterior: datos.cierre?.previa?.cierreAnterior ?? datos.cierreAnterior ?? 0,
    aciertoBacktest: datos.aciertoHistorico,
    variacionActualPct: undefined,
  }
  const previa = datos.cierre?.previa
  const sesion = datos.cierre?.sesion
  const cierre =
    sesion && (!previa || new Date(sesion.generadaEn) > new Date(previa.generadaEn))
      ? sesion
      : previa
  const objetivo = fechaNuevaYork(new Date(`${apertura.fecha}T16:00:00Z`))
  const futuro = objetivo > fechaNuevaYork(ahora)
  const pasado = objetivo < fechaNuevaYork(ahora)
  const dia = new Intl.DateTimeFormat("es-PE", {
    timeZone: "America/New_York",
    weekday: "long",
  }).format(new Date(`${apertura.fecha}T16:00:00Z`))
  return (
    <section className="day-predictions" aria-labelledby="titulo-predicciones-dia">
      <h2 id="titulo-predicciones-dia">
        {pasado
          ? `Señal del ${fechaTarjeta(apertura.fecha)}`
          : `¿Qué ${datos.activo === "VOO" ? "hará VOO" : "harán los futuros del S&P 500"} ${futuro ? `el ${dia}` : "hoy"}?`}
      </h2>
      <div className="day-predictions-grid">
        <TarjetaPrediccion
          titulo="Cómo abre"
          hora="9:30 a. m."
          senal={apertura}
          tipo="apertura"
          detalle={
            <>
              {datos.premarket.momento === "premarket" && (
                <details className="historical explanation-details">
                  <summary>¿Por qué?</summary>
                  <p className="copy">
                    {explicacion.texto
                      .replace(/futuros ES/g, "futuros del S&P 500")
                      .replace(
                        /\s*Históricamente la apertura siguió a los futuros el [\d.,]+ ?% de las veces\./i,
                        "",
                      )}
                  </p>
                  {explicacion.factores.length > 0 && (
                    <div className="details-section">
                      <b>Factores que más pesaron</b>
                      {explicacion.factores.map((factor) => (
                        <p className="fine-print" key={factor.nombre}>
                          {factor.nombre}: {factor.peso >= 0 ? "+" : ""}
                          {numero.format(factor.peso * 100)} pp
                        </p>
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
              )}
              <p className="calculated">
                {apertura.generadaEn
                  ? `Calculado a las ${horaNuevaYork(apertura.generadaEn)} (Nueva York).`
                  : "Hora de cálculo no disponible."}
              </p>
            </>
          }
        />
        {datos.activo === "VOO" && cierre && (
          <TarjetaPrediccion
            titulo="Cómo cierra"
            hora="4:00 p. m."
            senal={cierre}
            tipo="cierre"
            previa={previa}
            terminada={cierre.momento === "sesion" && terminoSesion(ahora, cierre.fecha)}
            ayuda={ayuda(
              "cómo cierra",
              "Compara el último precio del día con el de ayer. La mayor parte de la pista es lo que VOO ya lleva ganado o perdido; si baja o sube después de abrir es casi impredecible.",
            )}
          />
        )}
      </div>
    </section>
  )
}
