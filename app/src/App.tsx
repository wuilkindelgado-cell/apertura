import { useEffect, useState } from "react"
import {
  IconoAjustes,
  IconoCalendario,
  IconoHistorial,
  IconoHoy,
  IconoNoticias,
  type IconoProps,
} from "@/components/Iconos"
import { useRegisterSW } from "virtual:pwa-register/react"
import { Button } from "@/components/ui/button"
import { Toaster } from "@/components/ui/sonner"
import { ErrorPantalla } from "@/components/ErrorPantalla"
import {
  Agenda,
  Ajustes,
  Cargando,
  ErrorDatos,
  Hoy,
  Noticias,
  Resultados,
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
  type NoticiaDatos,
  type SimulacionDatos,
} from "@/lib/datos"
import "./App.css"
import "./identidad.css"

type Pagina = "hoy" | "noticias" | "resultados" | "agenda" | "ajustes"
type DatosHoy = { hoy: HoyDatos; explicacion: ExplicacionDatos; noticias: NoticiaDatos[] }
type DatosResultados = { historial: HistorialDatos; simulacion: SimulacionDatos }
type DatosAjustes = { ajustes: AjustesDatos; estado: EstadoPipeline }

const navegacion: Array<{
  id: Pagina
  etiqueta: string
  icono: (props: IconoProps) => React.ReactElement
}> = [
  { id: "hoy", etiqueta: "Hoy", icono: IconoHoy },
  { id: "noticias", etiqueta: "Noticias", icono: IconoNoticias },
  { id: "resultados", etiqueta: "Resultados", icono: IconoHistorial },
  { id: "agenda", etiqueta: "Agenda", icono: IconoCalendario },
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
  const [pagina, setPagina] = useState<Pagina>(() => {
    const valor = new URLSearchParams(window.location.search).get("pestana")
    return valor === "noticias" ||
      valor === "resultados" ||
      valor === "agenda" ||
      valor === "ajustes"
      ? valor
      : "hoy"
  })
  const [activo, setActivo] = useState<Activo>("VOO")
  const [rango, setRango] = useState<"hoy" | "semana">("hoy")
  const [recargaHoy, setRecargaHoy] = useState(0)
  const clave = [pagina, activo, rango, recargaHoy].join("|")
  const [carga, setCarga] = useState<{ clave: string; datos?: unknown; error?: string }>()

  useEffect(() => {
    if (pagina !== "hoy") return
    const recargar = () => {
      if (document.visibilityState === "visible") setRecargaHoy((valor) => valor + 1)
    }
    const intervalo = window.setInterval(recargar, 2 * 60_000)
    document.addEventListener("visibilitychange", recargar)
    return () => {
      window.clearInterval(intervalo)
      document.removeEventListener("visibilitychange", recargar)
    }
  }, [pagina])

  useEffect(() => {
    let vigente = true
    const cargar = async (): Promise<unknown> => {
      if (pagina === "hoy") {
        const [hoy, noticias] = await Promise.all([fuenteDatos.hoy(activo), fuenteDatos.noticias()])
        const explicacion = await fuenteDatos.explicacion(hoy.premarket.id)
        return { hoy, explicacion, noticias } satisfies DatosHoy
      }
      if (pagina === "noticias") return fuenteDatos.noticias()
      if (pagina === "resultados") {
        const [historial, simulacion] = await Promise.all([
          fuenteDatos.historial(activo),
          fuenteDatos.simulacion(activo),
        ])
        return { historial, simulacion } satisfies DatosResultados
      }
      if (pagina === "agenda") return fuenteDatos.calendario(rango)
      const [ajustes, estado] = await Promise.all([
        fuenteDatos.ajustes(),
        fuenteDatos.estadoPipeline(),
      ])
      return { ajustes, estado } satisfies DatosAjustes
    }
    cargar()
      .then((datos) => {
        if (vigente) setCarga({ clave, datos })
      })
      .catch((cause: unknown) => {
        if (vigente)
          setCarga({
            clave,
            error: cause instanceof Error ? cause.message : "Error inesperado",
          })
      })
    return () => {
      vigente = false
    }
  }, [clave, pagina, activo, rango])

  const cargando = carga?.clave !== clave
  const datos = cargando ? undefined : carga?.datos
  const error = cargando ? "" : (carga?.error ?? "")
  const setError = (mensaje: string) => setCarga({ clave, datos, error: mensaje })
  const guardarAvisos = async (avisos: AjustesDatos["avisos"]) => {
    try {
      await fuenteDatos.guardarAjustes?.(avisos)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "No se pudieron guardar los ajustes.")
      throw cause
    }
  }

  let contenido: React.ReactNode = <Cargando />
  if (!cargando && error) contenido = <ErrorDatos error={error} />
  else if (!cargando && pagina === "hoy") {
    const pantalla = datos as DatosHoy
    contenido = (
      <Hoy
        datos={pantalla.hoy}
        explicacion={pantalla.explicacion}
        noticias={pantalla.noticias}
        alVerNoticias={() => setPagina("noticias")}
      />
    )
  } else if (!cargando && pagina === "noticias") {
    contenido = <Noticias noticias={datos as NoticiaDatos[]} />
  } else if (!cargando && pagina === "resultados") {
    const pantalla = datos as DatosResultados
    contenido = <Resultados historial={pantalla.historial} simulacion={pantalla.simulacion} />
  } else if (!cargando && pagina === "agenda") {
    contenido = <Agenda eventos={datos as EventoEconomico[]} rango={rango} setRango={setRango} />
  } else if (!cargando) {
    const pantalla = datos as DatosAjustes
    contenido = (
      <Ajustes datos={pantalla.ajustes} estado={pantalla.estado} alCambiar={guardarAvisos} />
    )
  }

  const muestraSelector = pagina === "hoy" || pagina === "resultados"
  return (
    <div className="app-shell">
      <header className="app-header">
        <a
          className="wordmark"
          href="#inicio"
          onClick={(event) => {
            event.preventDefault()
            setPagina("hoy")
          }}
        >
          <img src="/apple-touch-icon.png" alt="" /> Oráculo
        </a>
        {muestraSelector && (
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
              Futuros S&amp;P
            </button>
          </div>
        )}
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
