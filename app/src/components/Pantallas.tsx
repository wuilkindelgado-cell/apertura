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
    <span className={positiva ? "positive" : "negative"}>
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
      <div className="range-label">
        Rango esperado (80 %):{" "}
        <strong>
          {conSigno(bajo)} a {conSigno(alto)}
        </strong>
      </div>
      <div className="range-track">
        <span
          style={{ left: `${posicion(bajo)}%`, width: `${posicion(alto) - posicion(bajo)}%` }}
        />
        <i style={{ left: `${posicion(centro)}%` }} />
      </div>
      <span className="range-center">Centro {conSigno(centro)}</span>
    </div>
  )
}

export function Hoy({ datos, irAExplicacion }: { datos: HoyDatos; irAExplicacion: () => void }) {
  const p = datos.premarket
  return (
    <section aria-labelledby="titulo-hoy">
      <h1 id="titulo-hoy">Hoy</h1>
      <p className="subtle">
        {primeraMayuscula(fechaLarga.format(new Date(`${p.fecha}T14:00:00Z`)))} ·{" "}
        {datos.activo === "ES=F" ? "Futuros ES" : "VOO"}
      </p>
      <Card className="signal-card">
        <CardHeader>
          <CardDescription>SEÑAL PREMARKET</CardDescription>
          <CardTitle className="signal-heading">
            <span>{p.direccion.toUpperCase()}</span>
            <strong
              className={
                p.direccion === "alza" ? "positive" : p.direccion === "baja" ? "negative" : ""
              }
            >
              {porcentaje.format(datos.aciertoHistorico)}
            </strong>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <p className="method">
            <Info size={15} /> {datos.metodo}
          </p>
          <p className="historical">
            Ese porcentaje es el acierto histórico de esta señal en el backtest, no una predicción
            de la IA.
          </p>
          <Rango bajo={p.rangoBajoPct} alto={p.rangoAltoPct} centro={p.variacionEsperadaPct} />
          <Badge variant="secondary">Premarket · 8:50 ET</Badge>
        </CardContent>
      </Card>
      <Card className="neutral-card">
        <CardContent>
          <strong>Señal nocturna: Sin señal</strong>
          <span> Probabilidad histórica de alza: {porcentaje.format(datos.nocturna.probAlza)}</span>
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
                  {Array.from({ length: evento.importancia }, (_, i) => (
                    <i key={i} />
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
          <div className="chart" role="img" aria-label="Gráfico de evolución de la cartera">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={datos.evolucion}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="fecha" />
                <YAxis width={45} />
                <Tooltip formatter={(v) => moneda.format(Number(v))} />
                <Legend />
                <Area
                  type="monotone"
                  dataKey="cartera"
                  name="Cartera"
                  stroke="#0f766e"
                  fill="#99f6e4"
                />
                <Area
                  type="monotone"
                  dataKey="mantener"
                  name="Comprar y mantener"
                  stroke="#64748b"
                  fill="#cbd5e1"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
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
