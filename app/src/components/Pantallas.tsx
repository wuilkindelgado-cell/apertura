import { useState } from "react"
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
import { AlertTriangle, Check, ExternalLink, Info, X } from "lucide-react"
import { IconoSimulacion } from "@/components/Iconos"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Progress } from "@/components/ui/progress"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import type {
  AjustesDatos,
  EstadoPipeline,
  EventoEconomico,
  ExplicacionDatos,
  HistorialDatos,
  HoyDatos,
  SimulacionDatos,
} from "@/lib/datos"
import { formatoHoras, primeraMayuscula } from "@/lib/formato"

const porcentaje = new Intl.NumberFormat("es-PE", { style: "percent", maximumFractionDigits: 1 })
const numero = new Intl.NumberFormat("es-PE", { maximumFractionDigits: 2 })
const moneda = new Intl.NumberFormat("es-PE", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
})
const fechaLarga = new Intl.DateTimeFormat("es-PE", {
  weekday: "long",
  day: "numeric",
  month: "long",
  timeZone: "America/New_York",
})

function Variacion({ value }: { value: number }) {
  const positiva = value >= 0
  return (
    <span className={`market-change ${positiva ? "positive" : "negative"}`}>
      {positiva ? "+" : ""}
      {numero.format(value)} %
    </span>
  )
}
function conSigno(valor: number) {
  return `${valor > 0 ? "+" : ""}${numero.format(valor)} %`
}
function Rango({ bajo, alto, centro }: { bajo: number; alto: number; centro: number }) {
  // Escala simétrica alrededor de 0 para que el 0 quede siempre al medio de la barra.
  const limite = Math.max(Math.abs(bajo), Math.abs(alto), 0.5) * 1.25
  const posicion = (valor: number) => ((valor + limite) / (2 * limite)) * 100
  return (
    <div className="range" aria-label={`Rango esperado de ${bajo} a ${alto} por ciento`}>
      <div className="range-label">Rango esperado (80 %)</div>
      <div className="range-track">
        <span
          style={{ left: `${posicion(bajo)}%`, width: `${posicion(alto) - posicion(bajo)}%` }}
        />
        <i style={{ left: `${posicion(centro)}%` }} />
      </div>
      <div className="range-meta">
        <span>{conSigno(bajo)}</span>
        <span className="range-center">Centro {conSigno(centro)}</span>
        <span>{conSigno(alto)}</span>
      </div>
    </div>
  )
}

export function Hoy({ datos, irAExplicacion }: { datos: HoyDatos; irAExplicacion: () => void }) {
  const p = datos.premarket
  const signalClass =
    p.direccion === "alza"
      ? "signal-alza"
      : p.direccion === "baja"
        ? "signal-baja"
        : "signal-neutral"
  const arrow = p.direccion === "alza" ? "\u2191" : p.direccion === "baja" ? "\u2193" : "\u2192"
  return (
    <section aria-labelledby="titulo-hoy">
      <h1 id="titulo-hoy">Hoy</h1>
      <p className="subtle">
        {primeraMayuscula(fechaLarga.format(new Date(`${p.fecha}T14:00:00Z`)))} ·{" "}
        {datos.activo === "ES=F" ? "Futuros ES" : "VOO"}
      </p>
      <Card className={`signal-card ${signalClass}`}>
        <CardHeader>
          <CardDescription>SEÑAL PREMARKET</CardDescription>
          <CardTitle className="signal-heading">
            <span className="signal-direction">
              {p.direccion.toUpperCase()} <i aria-hidden="true">{arrow}</i>
            </span>
            <span className="signal-accuracy">
              <strong
                className={
                  p.direccion === "alza" ? "positive" : p.direccion === "baja" ? "negative" : ""
                }
              >
                {porcentaje.format(datos.aciertoHistorico)}
              </strong>
              <small>acierto histórico</small>
            </span>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <p className="method">
            <Info size={15} /> {datos.metodo}
          </p>
          <details className="historical">
            <summary>¿Qué significa el porcentaje?</summary>
            <p>
              Ese porcentaje es el acierto histórico de esta señal en el backtest, no una predicción
              de la IA.
            </p>
          </details>
          <Rango bajo={p.rangoBajoPct} alto={p.rangoAltoPct} centro={p.variacionEsperadaPct} />
          <Badge variant="secondary">Premarket · 8:50 ET</Badge>
        </CardContent>
      </Card>
      <Card className="neutral-card">
        <CardContent>
          <span className="neutral-dot" aria-hidden="true" />
          <div>
            <strong>Señal nocturna: Sin señal</strong>
            <span>
              Probabilidad histórica de alza: {porcentaje.format(datos.nocturna.probAlza)}
            </span>
          </div>
        </CardContent>
      </Card>
      <div className="section-heading">
        <h2>Mercados globales</h2>
        <span>Antes de apertura</span>
      </div>
      <Card className="market-card">
        <CardContent>
          {datos.mercados.map((mercado) => (
            <div className="market-row" key={mercado.nombre}>
              <span>{mercado.nombre}</span>
              <span className="market-value">
                {mercado.valor} <Variacion value={mercado.variacion} />
              </span>
            </div>
          ))}
        </CardContent>
      </Card>
      <button className="link-button" type="button" onClick={irAExplicacion}>
        Ver explicación <span aria-hidden="true">→</span>
      </button>
      <p className="legal">
        <Info size={15} /> No es asesoría financiera.
      </p>
    </section>
  )
}
export function Explicacion({ datos }: { datos: ExplicacionDatos }) {
  return (
    <section aria-labelledby="titulo-explicacion">
      <h1 id="titulo-explicacion">Explicación</h1>
      <p className="subtle">Qué factores acompañan la señal</p>
      <Card>
        <CardHeader>
          <CardTitle>Contexto del mercado</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="copy">{datos.texto}</p>
        </CardContent>
      </Card>
      <h2>Factores principales</h2>
      <Card>
        <CardContent>
          {datos.factores.length === 0 && (
            <p className="subtle vacio">
              Esta señal usa un solo dato: cuánto se movieron los futuros ES durante la noche.
            </p>
          )}
          {datos.factores.map((factor) => (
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
        </CardContent>
      </Card>
      <h2>Noticias clave</h2>
      <Card>
        <CardContent>
          {datos.noticias.length === 0 && (
            <p className="subtle vacio">Todavía no hay noticias asociadas a esta predicción.</p>
          )}
          {datos.noticias.map((noticia) => (
            <a className="news" href={noticia.url} key={noticia.titulo}>
              <span>
                <b>{noticia.titulo}</b>
                <small>{noticia.fuente}</small>
              </span>
              <ExternalLink size={16} />
            </a>
          ))}
        </CardContent>
      </Card>
    </section>
  )
}
export function Historial({ datos }: { datos: HistorialDatos }) {
  return (
    <section aria-labelledby="titulo-historial">
      <h1 id="titulo-historial">Historial</h1>
      <p className="subtle">La señal se compara con líneas base simples.</p>
      <div className="metric-grid">
        {datos.metricas.map((m) => (
          <Card key={m.etiqueta}>
            <CardContent>
              <small>{m.etiqueta}</small>
              <strong>{porcentaje.format(m.acierto)}</strong>
              <span>en rango {porcentaje.format(m.rango)}</span>
              {m.dias !== undefined && (
                <span>
                  {m.dias} {m.dias === 1 ? "día medido" : "días medidos"}
                </span>
              )}
            </CardContent>
          </Card>
        ))}
      </div>
      <h2>Comparación honesta</h2>
      <Card>
        <CardContent>
          {datos.lineasBase.map((base) => (
            <div className="comparison" key={base.nombre}>
              <span>{base.nombre}</span>
              <b>{porcentaje.format(base.acierto)}</b>
            </div>
          ))}
          <p className="fine-print">
            El backtest no demuestra que un modelo mejore de forma estadísticamente clara estas
            líneas base.
          </p>
        </CardContent>
      </Card>
      <h2>Días recientes</h2>
      <Card>
        <CardContent>
          {datos.dias.map((dia) => (
            <div className="day" key={dia.fecha}>
              <span>
                {new Intl.DateTimeFormat("es-PE", {
                  day: "numeric",
                  month: "short",
                  timeZone: "UTC",
                }).format(new Date(`${dia.fecha}T00:00:00Z`))}
              </span>
              <span>{dia.direccion}</span>
              <span>{dia.resultado}</span>
              {dia.acerto ? (
                <Check className="positive" aria-label="Acierto" size={17} />
              ) : (
                <X className="negative" aria-label="No acertó" size={17} />
              )}
              {dia.dentroRango && <Badge variant="outline">En rango</Badge>}
            </div>
          ))}
        </CardContent>
      </Card>
    </section>
  )
}
export function Calendario({
  eventos,
  rango,
  setRango,
}: {
  eventos: EventoEconomico[]
  rango: "hoy" | "semana"
  setRango: (r: "hoy" | "semana") => void
}) {
  return (
    <section aria-labelledby="titulo-calendario">
      <h1 id="titulo-calendario">Calendario</h1>
      <p className="subtle">Hora de Nueva York y Lima</p>
      <Tabs value={rango} onValueChange={(value) => setRango(value as "hoy" | "semana")}>
        <TabsList>
          <TabsTrigger value="hoy">Hoy</TabsTrigger>
          <TabsTrigger value="semana">Semana</TabsTrigger>
        </TabsList>
      </Tabs>
      <div className="event-list">
        {eventos.map((evento) => {
          const horas = formatoHoras(evento.fechaHora)
          return (
            <Card key={evento.id}>
              <CardContent className="event">
                <div
                  className={`importance i-${evento.importancia}`}
                  aria-label={`${evento.importancia} de 3 de importancia`}
                >
                  {Array.from({ length: 3 }, (_, i) => (
                    <i key={i} className={i < evento.importancia ? "on" : ""} />
                  ))}
                </div>
                <div>
                  <b>{evento.nombre}</b>
                  <p>
                    <time dateTime={evento.fechaHora}>{horas.et} ET</time> · {horas.lima} Lima
                  </p>
                  {evento.previsto && <small>Previsto: {evento.previsto}</small>}
                </div>
              </CardContent>
            </Card>
          )
        })}
      </div>
    </section>
  )
}
export function Simulacion({ datos }: { datos: SimulacionDatos }) {
  return (
    <section aria-labelledby="titulo-simulacion">
      <h1 id="titulo-simulacion">Simulación</h1>
      <p className="subtle">Paper trading; no opera dinero real.</p>
      <div className="metric-grid">
        <Card>
          <CardContent>
            <small>Capital inicial</small>
            <strong>{moneda.format(datos.capitalInicial)}</strong>
          </CardContent>
        </Card>
        <Card>
          <CardContent>
            <small>Valor actual</small>
            <strong>{moneda.format(datos.valorActual)}</strong>
          </CardContent>
        </Card>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Cartera vs. comprar y mantener</CardTitle>
        </CardHeader>
        <CardContent>
          {datos.evolucion.length < 2 ? (
            <div className="chart-empty" role="status">
              <IconoSimulacion size={36} />
              <p>La gráfica aparece después de la primera operación simulada.</p>
            </div>
          ) : (
            <div className="chart" role="img" aria-label="Gráfico de evolución de la cartera">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={datos.evolucion}>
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
                    width={45}
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: "#8e8e93", fontSize: 11 }}
                  />
                  <Tooltip
                    formatter={(v) => moneda.format(Number(v))}
                    contentStyle={{
                      background: "var(--fondo-tarjeta)",
                      border: "none",
                      borderRadius: 10,
                      boxShadow: "0 4px 12px rgb(0 0 0 / 18%)",
                    }}
                  />
                  <Legend />
                  <Area
                    type="monotone"
                    dataKey="cartera"
                    name="Cartera"
                    stroke="#34c759"
                    fill="url(#carteraGradient)"
                  />
                  <Area
                    type="monotone"
                    dataKey="mantener"
                    name="Comprar y mantener"
                    stroke="#8e8e93"
                    fill="url(#mantenerGradient)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>
      <h2>Operaciones</h2>
      <Card>
        <CardContent>
          {datos.operaciones.length === 0 ? (
            <p className="subtle">La simulación empieza con la próxima predicción nocturna.</p>
          ) : (
            datos.operaciones.map((op) => (
              <div className="operation" key={`${op.fecha}-${op.accion}`}>
                <span>
                  <b>{op.accion}</b>
                  <small>{op.fecha}</small>
                </span>
                <b className={op.ganancia >= 0 ? "positive" : "negative"}>
                  {op.ganancia >= 0 ? "+" : ""}
                  {moneda.format(op.ganancia)}
                </b>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </section>
  )
}
export function Ajustes({
  datos,
  estado,
  alCambiar,
}: {
  datos: AjustesDatos
  estado?: EstadoPipeline
  alCambiar: (avisos: AjustesDatos["avisos"]) => void
}) {
  const [avisos, setAvisos] = useState(datos.avisos)
  const actualizar = (clave: keyof typeof avisos, value: boolean) => {
    const siguiente = { ...avisos, [clave]: value }
    setAvisos(siguiente)
    alCambiar(siguiente)
  }
  return (
    <section aria-labelledby="titulo-ajustes">
      <h1 id="titulo-ajustes">Ajustes</h1>
      <p className="subtle">Notificaciones y administración</p>
      <h2>Avisos</h2>
      <Card>
        <CardContent>
          {(
            [
              ["premarket", "Predicción premarket", "8:50 ET"],
              ["resultado", "Resultado de la apertura", "9:40 ET"],
              ["nocturna", "Predicción nocturna", "16:45 ET"],
            ] as const
          ).map(([clave, titulo, hora]) => (
            <label className="setting" key={clave}>
              <span>
                <b>{titulo}</b>
                <small>{hora}</small>
              </span>
              <Switch
                checked={avisos[clave]}
                onCheckedChange={(value) => actualizar(clave, value)}
                aria-label={titulo}
              />
            </label>
          ))}
        </CardContent>
      </Card>
      {datos.rol === "admin" && estado && (
        <>
          <h2>Admin · Pipeline</h2>
          <Card>
            <CardContent>
              {estado.tareas.map((tarea) => (
                <div className="pipeline" key={`${tarea.tarea}-${tarea.inicio}`}>
                  <span>
                    <b>{tarea.tarea}</b>
                    <small>
                      {formatoHoras(tarea.inicio).et} ET · {tarea.registros} registros
                    </small>
                  </span>
                  <Badge variant={tarea.estado === "ok" ? "secondary" : "destructive"}>
                    {tarea.estado}
                  </Badge>
                </div>
              ))}
            </CardContent>
          </Card>
          {estado.modeloActivo && (
            <Card>
              <CardContent>
                <b>Modelo activo: {estado.modeloActivo.version}</b>
                <p>
                  {estado.modeloActivo.algoritmo} · Backtest{" "}
                  {porcentaje.format(estado.modeloActivo.aciertoBacktest)} · rango{" "}
                  {porcentaje.format(estado.modeloActivo.coberturaRango)}
                </p>
              </CardContent>
            </Card>
          )}
        </>
      )}
      <p className="legal">
        <AlertTriangle size={15} /> No es asesoría financiera.
      </p>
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
