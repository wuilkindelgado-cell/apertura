import { useEffect, useRef, useState } from "react"
import { App as AppNativa } from "@capacitor/app"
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
import { Bienvenida, bienvenidaVista } from "@/components/Bienvenida"
import { buscarVersionNueva, ENLACE_APK, esApp } from "@/lib/nativo"
import {
  Agenda,
  Ajustes,
  Cargando,
  ErrorDatos,
  Hoy,
  Noticias,
  Resultados,
} from "@/components/Pantallas"
import { guardarEnCache, leerDeCache } from "@/lib/cache"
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
interface Carga {
  vista: string
  datos?: unknown
  actualizadoEn?: number
  error?: string
}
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

const horaLocal = new Intl.DateTimeFormat("es-PE", { hour: "numeric", minute: "2-digit" })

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
  const vista =
    pagina === "hoy" || pagina === "resultados"
      ? `${pagina}|${activo}`
      : pagina === "agenda"
        ? `${pagina}|${rango}`
        : pagina
  const [carga, setCarga] = useState<Carga>()
  const [verBienvenida, setVerBienvenida] = useState(() => !bienvenidaVista())
  const [versionNueva, setVersionNueva] = useState<string>()
  const paginaActual = useRef(pagina)

  useEffect(() => {
    paginaActual.current = pagina
  }, [pagina])

  // En la APK: el botón «atrás» de Android vuelve a Hoy y, desde Hoy, cierra la app.
  useEffect(() => {
    if (!esApp()) return
    const escucha = AppNativa.addListener("backButton", () => {
      if (paginaActual.current !== "hoy") setPagina("hoy")
      else void AppNativa.exitApp()
    })
    void buscarVersionNueva().then(setVersionNueva)
    return () => {
      void escucha.then((manejador) => manejador.remove())
    }
  }, [])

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
        // Los ajustes se editan en pantalla: guardarlos mostraría valores viejos al volver.
        if (pagina !== "ajustes") guardarEnCache(vista, datos)
        if (pagina === "hoy") guardarEnCache("noticias", (datos as DatosHoy).noticias)
        if (vigente) setCarga({ vista, datos, actualizadoEn: Date.now() })
      })
      .catch((cause: unknown) => {
        if (vigente)
          setCarga({
            vista,
            error: cause instanceof Error ? cause.message : "Error inesperado",
          })
      })
    return () => {
      vigente = false
    }
  }, [vista, pagina, activo, rango, recargaHoy])

  // Mientras llega la respuesta (o si falla), se ve lo último que se guardó de esta pantalla.
  const actual = carga?.vista === vista ? carga : undefined
  const guardado = actual?.datos === undefined ? leerDeCache(vista) : undefined
  const datos = actual?.datos ?? guardado?.datos
  const error = datos === undefined ? (actual?.error ?? "") : ""
  const cargando = datos === undefined && !error
  const aviso =
    guardado && (actual?.error || guardado.antiguo)
      ? `${actual?.error ? "No se pudo actualizar." : "Actualizando…"} Datos de las ${horaLocal.format(guardado.guardadoEn)}.`
      : ""
  const setError = (mensaje: string) => setCarga({ vista, error: mensaje })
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
        actualizadoEn={actual?.actualizadoEn}
        alVerNoticias={() => setPagina("noticias")}
      />
    )
  } else if (!cargando && pagina === "noticias") {
    contenido = (
      <Noticias noticias={datos as NoticiaDatos[]} actualizadoEn={actual?.actualizadoEn} />
    )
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
        {versionNueva && (
          <p className="stale-signal pendiente update-app" role="status">
            Hay una versión nueva de Oráculo ({versionNueva}).{" "}
            <a href={ENLACE_APK}>Descargar e instalar</a>
          </p>
        )}
        {aviso && (
          <p className="stale-signal pendiente" role="status">
            {aviso}
          </p>
        )}
        <ErrorPantalla key={vista}>{contenido}</ErrorPantalla>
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
      {/* En la APK el código viene dentro de la app: el service worker no aplica. */}
      {!esApp() && <ActualizacionPwa />}
      {verBienvenida && <Bienvenida alTerminar={() => setVerBienvenida(false)} />}
      <Toaster />
    </div>
  )
}

export default App
