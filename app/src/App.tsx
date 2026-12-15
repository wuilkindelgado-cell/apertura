import { useEffect, useState } from "react"
import {
  IconoAjustes,
  IconoCalendario,
  IconoExplicacion,
  IconoHistorial,
  IconoHoy,
  IconoSimulacion,
  type IconoProps,
} from "@/components/Iconos"
import { useRegisterSW } from "virtual:pwa-register/react"
import { Button } from "@/components/ui/button"
import { Toaster } from "@/components/ui/sonner"
import { ErrorPantalla } from "@/components/ErrorPantalla"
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
const navegacion: Array<{
  id: Pagina
  etiqueta: string
  icono: (props: IconoProps) => React.ReactElement
}> = [
  { id: "hoy", etiqueta: "Hoy", icono: IconoHoy },
  { id: "explicacion", etiqueta: "Explicación", icono: IconoExplicacion },
  { id: "historial", etiqueta: "Historial", icono: IconoHistorial },
  { id: "calendario", etiqueta: "Calendario", icono: IconoCalendario },
  { id: "simulacion", etiqueta: "Simulación", icono: IconoSimulacion },
  { id: "ajustes", etiqueta: "Ajustes", icono: IconoAjustes },
]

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
  // Los datos se guardan junto con la clave (pantalla + activo + rango) que los pidió: así una pantalla nunca se
  // dibuja con los datos de otra durante el cambio de pestaña, que es lo que dejaba la app en blanco.
  const clave = `${pagina}|${activo}|${rango}`
  const [carga, setCarga] = useState<{ clave: string; datos?: unknown; error?: string }>()
  const [estado, setEstado] = useState<EstadoPipeline>()
  useEffect(() => {
    let vigente = true
    const cargar = async (): Promise<unknown> => {
      if (pagina === "hoy") return fuenteDatos.hoy(activo)
      if (pagina === "explicacion") {
        const hoy = await fuenteDatos.hoy(activo)
        return fuenteDatos.explicacion(hoy.premarket.id)
      }
      if (pagina === "historial") return fuenteDatos.historial(activo)
      if (pagina === "calendario") return fuenteDatos.calendario(rango)
      if (pagina === "simulacion") return fuenteDatos.simulacion(activo)
      const [ajustes, pipeline] = await Promise.all([
        fuenteDatos.ajustes(),
        fuenteDatos.estadoPipeline(),
      ])
      if (vigente) setEstado(pipeline)
      return ajustes
    }
    cargar()
      .then((datos) => {
        if (vigente) setCarga({ clave, datos })
      })
      .catch((cause: unknown) => {
        if (vigente)
          setCarga({ clave, error: cause instanceof Error ? cause.message : "Error inesperado" })
      })
    return () => {
      vigente = false
    }
  }, [clave, pagina, activo, rango])
  const cargando = carga?.clave !== clave
  const datos = cargando ? undefined : carga?.datos
  const error = cargando ? "" : (carga?.error ?? "")
  const setError = (mensaje: string) => setCarga({ clave, datos, error: mensaje })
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
          <img src="/apple-touch-icon.png" alt="" /> Apertura
        </a>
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
        {esModoDemo && <small className="demo">Modo demo: datos de ejemplo</small>}
      </header>
      <main id="inicio" className="content">
        <ErrorPantalla key={clave}>{contenido}</ErrorPantalla>
      </main>
      <nav className="bottom-nav" aria-label="Navegación principal">
        {navegacion.map(({ id, etiqueta, icono: Icono }) => (
          <button
            type="button"
            key={id}
            className={pagina === id ? "active" : ""}
            onClick={() => setPagina(id)}
          >
            <Icono size={26} activo={pagina === id} />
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
