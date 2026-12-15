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
import { AlertTriangle, ExternalLink, Info } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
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
  return (valor > 0 ? "+" : "") + numero.format(valor) + " %"
}

function Rango({ bajo, alto, centro }: { bajo: number; alto: number; centro: number }) {
  const limite = Math.max(Math.abs(bajo), Math.abs(alto), 0.5) * 1.25
  const posicion = (valor: number) => ((valor + limite) / (2 * limite)) * 100
  return (
    <div className="range" aria-label={"Rango esperado de " + bajo + " a " + alto + " por ciento"}>
      <div className="range-track">
        <span
          style={{ left: posicion(bajo) + "%", width: posicion(alto) - posicion(bajo) + "%" }}
        />
        <i style={{ left: posicion(centro) + "%" }} />
      </div>
      <div className="range-meta">
        <span>{conSigno(bajo)}</span>
        <span className="range-center">Centro {conSigno(centro)}</span>
        <span>{conSigno(alto)}</span>
      </div>
    </div>
  )
}

function nombreMercado(nombre: string) {
  if (nombre === "Futuros ES") return "Futuros S&P 500"
  if (nombre === "Rend. Tesoro 10a") return "Bono EE. UU. 10 años"
  return nombre
}

const DIRECCION_SIMPLE: Record<string, string> = {
  alza: "Sube",
  baja: "Baja",
  neutral: "Sin señal",
}

export function Hoy({ datos, explicacion }: { datos: HoyDatos; explicacion: ExplicacionDatos }) {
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
      ? "Todavía no hay señal para mañana. Históricamente sube " +
        porcentaje.format(manana.probAlza) +
        " de los días."
      : "Primera idea para mañana: probablemente " +
        (manana.direccion === "alza" ? "suba" : "baje") +
        "."

  return (
    <section aria-labelledby="titulo-hoy">
      <h1 id="titulo-hoy">Hoy</h1>
      <p className="subtle">
        {primeraMayuscula(fechaLarga.format(new Date(p.fecha + "T14:00:00Z")))} · Apertura de las
        9:30 a. m. (Nueva York)
      </p>
      <Card className={"signal-card " + signalClass}>
        <CardHeader>
          <CardTitle className="signal-direction">{frase}</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="movement">
            Movimiento esperado: entre {conSigno(p.rangoBajoPct)} y {conSigno(p.rangoAltoPct)}
          </p>
          <Rango bajo={p.rangoBajoPct} alto={p.rangoAltoPct} centro={p.variacionEsperadaPct} />
          <p className="range-note">8 de cada 10 días la apertura cayó dentro de este rango.</p>
          <p className="confidence">
            Esta señal acertó {Math.round(datos.aciertoHistorico * 100)} de cada 100 veces en el
            pasado.
          </p>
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
            Calculado a las 8:50 a. m. (Nueva York) con los futuros del S&P 500.
          </p>
        </CardContent>
      </Card>
      <Card className="neutral-card">
        <CardContent>
          <span className="neutral-dot" aria-hidden="true" />
          <div>
            <strong>Mañana</strong>
            <span>{ideaManana}</span>
          </div>
        </CardContent>
      </Card>
      {mercados.length > 0 && (
        <>
          <div className="section-heading">
            <h2>El mundo esta mañana</h2>
          </div>
          <Card className="market-card">
            <CardContent>
              {mercados.map((mercado) => (
                <div className="market-row" key={mercado.nombre}>
                  <span>{nombreMercado(mercado.nombre)}</span>
                  <span className="market-value">
                    {mercado.valor} <Variacion value={mercado.variacion} />
                  </span>
                </div>
              ))}
            </CardContent>
          </Card>
        </>
      )}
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
  const dias = total?.dias ?? historial.dias.length
  const aciertos = Math.round((total?.acierto ?? 0) * dias)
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
          <strong>
            Acertó {aciertos} de {dias} {dias === 1 ? "día" : "días"}
          </strong>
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
            historial.dias.map((dia) => (
              <p className="day-simple" key={dia.fecha}>
                {fechaCorta.format(new Date(dia.fecha + "T00:00:00Z"))} · dijo{" "}
                {DIRECCION_SIMPLE[dia.direccion.toLowerCase()] ?? dia.direccion} · abrió{" "}
                {dia.resultado.startsWith("-") ? dia.resultado : `+${dia.resultado}`} ·{" "}
                {dia.acerto ? "✓ Acertó" : "✗ Falló"}
              </p>
            ))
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
                        width={45}
                        axisLine={false}
                        tickLine={false}
                        tick={{ fill: "#8e8e93", fontSize: 11 }}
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
      {eventos.length === 0 ? (
        <p className="subtle vacio agenda-empty">No hay anuncios importantes en este periodo.</p>
      ) : (
        <div className="event-list">
          {eventos.map((evento) => {
            const horas = formatoHoras(evento.fechaHora)
            return (
              <Card key={evento.id}>
                <CardContent className="event">
                  <Badge className={"importance-pill i-" + evento.importancia}>
                    {importancia(evento.importancia)}
                  </Badge>
                  <div>
                    <b>{evento.nombre}</b>
                    <p>
                      <time dateTime={evento.fechaHora}>{horas.et} Nueva York</time> · {horas.lima}{" "}
                      Lima
                    </p>
                    {evento.previsto && <small>Previsto: {evento.previsto}</small>}
                  </div>
                </CardContent>
              </Card>
            )
          })}
        </div>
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
      <h2>Avisos</h2>
      <Card>
        <CardContent>
          {(
            [
              ["premarket", "Señal de la mañana (8:50 a. m.)"],
              ["resultado", "Resultado de la apertura (9:40 a. m.)"],
              ["nocturna", "Idea para mañana (4:45 p. m.)"],
            ] as const
          ).map(([clave, titulo]) => (
            <label className="setting" key={clave}>
              <span>
                <b>{titulo}</b>
                <small>Hora de Nueva York</small>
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
      <p className="fine-print">Los avisos al celular llegarán en una próxima versión.</p>
      <details className="info-details">
        <summary>¿Cómo funciona Apertura?</summary>
        <p>
          Predice si el VOO o los futuros del S&P 500 abrirán arriba o abajo de su cierre anterior.
        </p>
        <p>La señal sale de cuánto se movieron los futuros durante la noche.</p>
        <p>
          El rango muestra los movimientos en los que cayó la apertura 8 de cada 10 días parecidos.
        </p>
        <p>Esto no es asesoría financiera.</p>
      </details>
      {datos.rol === "admin" && estado && (
        <details className="info-details">
          <summary>Estado del sistema</summary>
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
