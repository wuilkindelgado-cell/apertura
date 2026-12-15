import { useEffect, useState } from "react"
import {
  BarChart3,
  CalendarDays,
  CircleHelp,
  Home,
  LineChart,
  LogOut,
  Settings,
} from "lucide-react"
import { useRegisterSW } from "virtual:pwa-register/react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Toaster } from "@/components/ui/sonner"
import {
  Ajustes,
  Calendario,
  Cargando,
  ErrorDatos,
  Explicacion,
  Historial,
  Hoy,
  Simulacion,
} from "@/components/Pantallas"
import {
  supabaseAuth,
  enviarEnlaceMagico,
  sesionInicial,
  usaSupabase,
  verificarCodigo,
} from "@/lib/auth"
import {
  esModoDemo,
  fuenteDatos,
  type Activo,
  type AjustesDatos,
  type EstadoPipeline,
  type EventoEconomico,
  type ExplicacionDatos,
  type HistorialDatos,
  type HoyDatos,
  type SimulacionDatos,
} from "@/lib/datos"
import "./App.css"

type Pagina = "hoy" | "explicacion" | "historial" | "calendario" | "simulacion" | "ajustes"
const navegacion: Array<{ id: Pagina; etiqueta: string; icono: typeof Home }> = [
  { id: "hoy", etiqueta: "Hoy", icono: Home },
  { id: "explicacion", etiqueta: "Explicación", icono: CircleHelp },
  { id: "historial", etiqueta: "Historial", icono: BarChart3 },
  { id: "calendario", etiqueta: "Calendario", icono: CalendarDays },
  { id: "simulacion", etiqueta: "Simulación", icono: LineChart },
  { id: "ajustes", etiqueta: "Ajustes", icono: Settings },
]

function Login() {
  const [email, setEmail] = useState("")
  const [codigo, setCodigo] = useState("")
  const [estado, setEstado] = useState<"idle" | "enviando" | "enviado" | "verificando" | "error">(
    "idle",
  )
  const [error, setError] = useState("")
  const [codigoEnviado, setCodigoEnviado] = useState(false)
  const fallo = (cause: unknown, mensaje: string) => {
    setError(cause instanceof Error ? cause.message : mensaje)
    setEstado("error")
  }
  const enviar = async (event: React.FormEvent) => {
    event.preventDefault()
    setEstado("enviando")
    try {
      await enviarEnlaceMagico(email)
      setCodigoEnviado(true)
      setEstado("enviado")
    } catch (cause) {
      fallo(cause, "No se pudo enviar el correo.")
    }
  }
  const verificar = async (event: React.FormEvent) => {
    event.preventDefault()
    setEstado("verificando")
    try {
      await verificarCodigo(email, codigo)
    } catch (cause) {
      fallo(cause, "El código no es válido o ya venció.")
    }
  }
  return (
    <main className="login-shell">
      <div className="brand-mark" aria-hidden="true">
        ↗
      </div>
      <h1>Apertura</h1>
      <p>Señales transparentes para VOO y futuros ES.</p>
      {!codigoEnviado ? (
        <form onSubmit={enviar} className="login-card">
          <h2>Solo por invitación</h2>
          <p>Ingresa el correo que recibió la invitación.</p>
          <Label htmlFor="email">Correo electrónico</Label>
          <Input
            id="email"
            type="email"
            required
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="correo@ejemplo.com"
          />
          <Button type="submit" disabled={estado === "enviando"}>
            {estado === "enviando" ? "Enviando…" : "Enviarme un código"}
          </Button>
          {estado === "error" && <p className="negative">{error}</p>}
        </form>
      ) : (
        <form onSubmit={verificar} className="login-card">
          <h2>Revisa tu correo</h2>
          <p>
            Escribe el código que llegó a <b>{email}</b> (o toca el enlace del correo si estás en el
            navegador).
          </p>
          <Label htmlFor="codigo">Código</Label>
          <Input
            id="codigo"
            inputMode="numeric"
            autoComplete="one-time-code"
            required
            value={codigo}
            onChange={(e) => setCodigo(e.target.value)}
            placeholder="12345678"
          />
          <Button type="submit" disabled={estado === "verificando"}>
            {estado === "verificando" ? "Verificando…" : "Entrar"}
          </Button>
          <Button
            type="button"
            variant="ghost"
            onClick={() => {
              setCodigoEnviado(false)
              setCodigo("")
              setEstado("idle")
            }}
          >
            Usar otro correo
          </Button>
          {estado === "error" && <p className="negative">{error}</p>}
        </form>
      )}
      <p className="legal">No es asesoría financiera.</p>
    </main>
  )
}
function ActualizacionPwa() {
  const {
    needRefresh: [needRefresh],
    updateServiceWorker,
  } = useRegisterSW()
  return needRefresh ? (
    <div className="update">
      <span>Nueva versión disponible</span>
      <Button size="sm" onClick={() => void updateServiceWorker(true)}>
        Actualizar
      </Button>
    </div>
  ) : null
}

function App() {
  const [pagina, setPagina] = useState<Pagina>("hoy")
  const [activo, setActivo] = useState<Activo>("VOO")
  const [rango, setRango] = useState<"hoy" | "semana">("hoy")
  const [datos, setDatos] = useState<unknown>(null)
  const [estado, setEstado] = useState<EstadoPipeline>()
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState("")
  const [sesionLista, setSesionLista] = useState(!usaSupabase)
  const [sesion, setSesion] = useState(false)
  useEffect(() => {
    if (!supabaseAuth) return
    void sesionInicial().then((actual) => {
      setSesion(Boolean(actual))
      setSesionLista(true)
    })
    const { data } = supabaseAuth.auth.onAuthStateChange((_event, actual) =>
      setSesion(Boolean(actual)),
    )
    return () => data.subscription.unsubscribe()
  }, [])
  useEffect(() => {
    if (!sesionLista || (usaSupabase && !sesion)) return
    let vigente = true
    setCargando(true)
    setError("")
    const cargar = async () => {
      try {
        if (pagina === "hoy") setDatos(await fuenteDatos.hoy(activo))
        if (pagina === "explicacion") {
          const hoy = await fuenteDatos.hoy(activo)
          setDatos(await fuenteDatos.explicacion(hoy.premarket.id))
        }
        if (pagina === "historial") setDatos(await fuenteDatos.historial(activo))
        if (pagina === "calendario") setDatos(await fuenteDatos.calendario(rango))
        if (pagina === "simulacion") setDatos(await fuenteDatos.simulacion(activo))
        if (pagina === "ajustes") {
          const [ajustes, pipeline] = await Promise.all([
            fuenteDatos.ajustes(),
            fuenteDatos.estadoPipeline(),
          ])
          setDatos(ajustes)
          setEstado(pipeline)
        }
      } catch (cause) {
        if (vigente) setError(cause instanceof Error ? cause.message : "Error inesperado")
      } finally {
        if (vigente) setCargando(false)
      }
    }
    void cargar()
    return () => {
      vigente = false
    }
  }, [pagina, activo, rango, sesion, sesionLista])
  if (!sesionLista) return <Cargando />
  if (usaSupabase && !sesion) return <Login />
  const guardarAvisos = (avisos: AjustesDatos["avisos"]) => {
    void fuenteDatos
      .guardarAjustes?.(avisos)
      .catch((cause: unknown) =>
        setError(cause instanceof Error ? cause.message : "No se pudieron guardar los ajustes."),
      )
  }
  let contenido: React.ReactNode = <Cargando />
  if (!cargando && error) contenido = <ErrorDatos error={error} />
  else if (!cargando && pagina === "hoy")
    contenido = <Hoy datos={datos as HoyDatos} irAExplicacion={() => setPagina("explicacion")} />
  else if (!cargando && pagina === "explicacion")
    contenido = <Explicacion datos={datos as ExplicacionDatos} />
  else if (!cargando && pagina === "historial")
    contenido = <Historial datos={datos as HistorialDatos} />
  else if (!cargando && pagina === "calendario")
    contenido = (
      <Calendario eventos={datos as EventoEconomico[]} rango={rango} setRango={setRango} />
    )
  else if (!cargando && pagina === "simulacion")
    contenido = <Simulacion datos={datos as SimulacionDatos} />
  else if (!cargando)
    contenido = <Ajustes datos={datos as AjustesDatos} estado={estado} alCambiar={guardarAvisos} />
  return (
    <div className="app-shell">
      <header className="app-header">
        <a
          className="wordmark"
          href="#inicio"
          onClick={(e) => {
            e.preventDefault()
            setPagina("hoy")
          }}
        >
          <span>↗</span> Apertura
        </a>
        {esModoDemo && <small className="demo">Modo demo: datos de ejemplo</small>}
        {usaSupabase && (
          <Button
            variant="ghost"
            size="icon"
            aria-label="Cerrar sesión"
            onClick={() => void supabaseAuth?.auth.signOut()}
          >
            <LogOut size={18} />
          </Button>
        )}
      </header>
      <main id="inicio" className="content">
        <div className="asset-selector" role="group" aria-label="Activo">
          <button
            type="button"
            className={activo === "VOO" ? "selected" : ""}
            onClick={() => setActivo("VOO")}
          >
            VOO
          </button>
          <button
            type="button"
            className={activo === "ES=F" ? "selected" : ""}
            onClick={() => setActivo("ES=F")}
          >
            Futuros ES
          </button>
        </div>
        {contenido}
      </main>
      <nav className="bottom-nav" aria-label="Navegación principal">
        {navegacion.map(({ id, etiqueta, icono: Icono }) => (
          <button
            type="button"
            key={id}
            className={pagina === id ? "active" : ""}
            onClick={() => setPagina(id)}
          >
            <Icono size={18} />
            <span>{etiqueta}</span>
          </button>
        ))}
      </nav>
      <ActualizacionPwa />
      <Toaster />
    </div>
  )
}
export default App
