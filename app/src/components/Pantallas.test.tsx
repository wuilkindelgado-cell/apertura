import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { vi } from "vitest"
import {
  Agenda,
  Ajustes,
  esPrecioEnVivoVisible,
  formatearVariacion,
  Hoy,
  mercadoAbiertoNuevaYork,
  Noticias,
  Resultados,
  sinEtiqueta,
} from "./Pantallas"
import { vaciarCache } from "@/lib/cache"
import { datosEjemplo, fuenteDatos } from "@/lib/datos"
import { formatoHoras } from "@/lib/formato"
import App from "@/App"

describe("pantallas", () => {
  it("renderiza Hoy con la frase y aviso legal", async () => {
    const datos = await datosEjemplo.hoy("VOO")
    render(<Hoy datos={datos} explicacion={await datosEjemplo.explicacion(datos.premarket.id)} />)
    expect(screen.getByText("Cómo abre")).toBeInTheDocument()
    expect(screen.getByText("Cómo cierra")).toBeInTheDocument()
    expect(screen.getAllByText("Arriba de ayer")).toHaveLength(2)
    expect(screen.getByText("Esto no es asesoría financiera.")).toBeInTheDocument()
  })

  it("muestra la explicación neutral y deja que la sesión reemplace la señal previa", async () => {
    const datos = await datosEjemplo.hoy("VOO")
    datos.premarket = { ...datos.premarket, direccion: "neutral" }
    datos.cierre = {
      previa: { ...datos.cierre!.previa!, direccion: "baja", generadaEn: "2026-12-14T14:15:00Z" },
      sesion: { ...datos.cierre!.sesion!, direccion: "alza", generadaEn: "2026-12-14T17:15:00Z" },
    }
    render(<Hoy datos={datos} explicacion={await datosEjemplo.explicacion(datos.premarket.id)} />)
    expect(
      screen.getByText("Los futuros casi no se movieron: puede abrir para cualquier lado."),
    ).toBeInTheDocument()
    expect(screen.getByText(/Actualizado a las/)).toBeInTheDocument()
    expect(screen.getByText(/Antes de abrir dijo: abajo/)).toBeInTheDocument()
  })

  it("no muestra predicción de cierre para los futuros", async () => {
    const datos = await datosEjemplo.hoy("ES=F")
    render(<Hoy datos={datos} explicacion={await datosEjemplo.explicacion(datos.premarket.id)} />)
    expect(screen.getByText("Cómo abre")).toBeInTheDocument()
    expect(screen.queryByText("Cómo cierra")).not.toBeInTheDocument()
  })

  it("muestra la fecha actual de Nueva York y calcula la hora de Lima del aviso", async () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date("2026-06-15T13:00:00Z")) // 9:00 a. m. en Nueva York, horario de verano.
    const datos = await datosEjemplo.hoy("VOO")
    datos.premarket = {
      ...datos.premarket,
      fecha: "2026-06-12",
      generadaEn: "2026-06-12T13:17:00Z",
    }
    try {
      render(<Hoy datos={datos} explicacion={await datosEjemplo.explicacion(datos.premarket.id)} />)
      expect(screen.getByText(/Lunes, 15 de junio/)).toBeInTheDocument()
      expect(screen.getByRole("status")).toHaveTextContent(/8:20.*Lima/)
      expect(screen.getByText(/Calculado a las/)).toBeInTheDocument()
    } finally {
      vi.useRealTimers()
    }
  })

  it("separa Hoy en noticias, mercados y última sesión", async () => {
    const datos = await datosEjemplo.hoy("VOO")
    render(
      <Hoy
        datos={datos}
        explicacion={await datosEjemplo.explicacion(datos.premarket.id)}
        noticias={await datosEjemplo.noticias()}
      />,
    )
    expect(screen.getByRole("heading", { name: "Lo que está pasando" })).toBeInTheDocument()
    expect(screen.getByRole("heading", { name: /^Mercados del mundo/ })).toBeInTheDocument()
    expect(screen.getByRole("heading", { name: /^Qué pasó el viernes/ })).toBeInTheDocument()
    expect(screen.getByText("✓ Acertó")).toBeInTheDocument()
    expect(screen.getByText("✗ Falló")).toBeInTheDocument()
  })

  it("en futuros muestra porcentajes, nunca un precio en cero", async () => {
    const datos = {
      ...(await datosEjemplo.hoy("ES=F")),
      cierre: undefined,
      cierreAnterior: undefined,
    }
    const { container } = render(
      <Hoy datos={datos} explicacion={await datosEjemplo.explicacion(datos.premarket.id)} />,
    )
    expect(screen.queryByText("Cómo cierra")).not.toBeInTheDocument()
    expect(container.textContent).toMatch(/entre \+0[.,]1 % y \+0[.,]48 %/)
    expect(container.textContent).not.toMatch(/\$\s?0[.,]00/)
  })

  it("la noche anterior explica que falta la señal y aun así da el rango", async () => {
    const base = await datosEjemplo.hoy("VOO")
    const datos = {
      ...base,
      premarket: base.nocturna,
      cierre: {
        previa: {
          ...base.cierre!.previa!,
          momento: "nocturna" as const,
          direccion: "neutral" as const,
        },
      },
    }
    const { container } = render(
      <Hoy datos={datos} explicacion={await datosEjemplo.explicacion(datos.premarket.id)} />,
    )
    expect(screen.getAllByText(/Todavía es pronto/)).toHaveLength(2)
    expect(container.textContent).toContain("Lo normal: entre")
    expect(container.textContent).not.toContain("Confianza de hoy")
  })

  it("renderiza Resultados con operaciones", async () => {
    render(
      <Resultados
        historial={await datosEjemplo.historial("VOO")}
        simulacion={await datosEjemplo.simulacion("VOO")}
      />,
    )
    expect(screen.getByRole("heading", { name: "Resultados" })).toBeInTheDocument()
    expect(screen.getByText("Cómo cierra")).toBeInTheDocument()
    expect(screen.getByText("3 de 4 días")).toBeInTheDocument()
    expect(screen.getByText(/Con \$10 000 ficticios hoy tendrías/)).toBeInTheDocument()
  })

  it("Resultados usa un solo signo, excluye Sin señal y alinea el anillo con el resumen", () => {
    render(
      <Resultados
        historial={{
          metricas: [{ etiqueta: "Total", acierto: 2 / 3, rango: 0, dias: 3 }],
          lineasBase: [],
          dias: [
            {
              fecha: "2026-12-11",
              direccion: "Alza",
              resultado: "+0.34 %",
              acerto: true,
              dentroRango: true,
            },
            {
              fecha: "2026-12-10",
              direccion: "Baja",
              resultado: "−0.12 %",
              acerto: true,
              dentroRango: true,
            },
            {
              fecha: "2026-12-09",
              direccion: "Alza",
              resultado: "-0.08 %",
              acerto: false,
              dentroRango: true,
            },
            {
              fecha: "2026-12-08",
              direccion: "Neutral",
              resultado: "+0.05 %",
              acerto: null,
              dentroRango: true,
            },
          ],
        }}
        simulacion={{ capitalInicial: 10000, valorActual: 10000, evolucion: [], operaciones: [] }}
      />,
    )
    expect(screen.getByText("Acertó 2 de 3 días")).toBeInTheDocument()
    expect(screen.getByLabelText("Acierto real 67 %")).toBeInTheDocument()
    expect(screen.getByText("(1 día sin señal no cuenta)")).toBeInTheDocument()
    expect(screen.getByText("+0.34 %")).toHaveClass("positive")
    expect(screen.getByText("−0.12 %")).toHaveClass("negative")
    expect(screen.getByLabelText("Sin señal: no se evalúa")).toHaveTextContent("—")
  })

  it("formatea variaciones con un único signo y respeta el horario de Nueva York", () => {
    expect(formatearVariacion(0.54)).toMatch(/^\+0[,.]54 %$/)
    expect(formatearVariacion(-0.32)).toMatch(/^−0[,.]32 %$/)
    expect(formatearVariacion(0)).toMatch(/^0 %$/)
    const abierto = new Date("2026-12-15T15:00:00Z") // 10:00 ET
    const cerrado = new Date("2026-12-15T21:05:00Z") // 16:05 ET
    expect(mercadoAbiertoNuevaYork(abierto)).toBe(true)
    expect(mercadoAbiertoNuevaYork(cerrado)).toBe(false)
    expect(esPrecioEnVivoVisible("2026-12-15T20:59:00Z", cerrado)).toBe(true)
    expect(esPrecioEnVivoVisible("2026-12-15T20:59:00Z", new Date("2026-12-15T21:31:00Z"))).toBe(
      false,
    )
  })

  it("explica cuando aún no hay operaciones", async () => {
    render(
      <Resultados
        historial={await datosEjemplo.historial("VOO")}
        simulacion={{ capitalInicial: 10000, valorActual: 10000, evolucion: [], operaciones: [] }}
      />,
    )
    expect(
      screen.getByText(
        "La simulación empieza con la próxima señal. Es dinero ficticio: no se opera nada real.",
      ),
    ).toBeInTheDocument()
  })

  it("renderiza Agenda y Ajustes", async () => {
    render(
      <>
        <Agenda
          eventos={await datosEjemplo.calendario("hoy")}
          rango="hoy"
          setRango={() => undefined}
        />
        <Ajustes
          datos={await datosEjemplo.ajustes()}
          estado={await datosEjemplo.estadoPipeline()}
          alCambiar={() => undefined}
        />
      </>,
    )
    expect(screen.getByRole("heading", { name: "Agenda" })).toBeInTheDocument()
    expect(screen.getByRole("heading", { name: "Ajustes" })).toBeInTheDocument()
  })

  it("agrupa la Agenda en una tarjeta por día", () => {
    const { container } = render(
      <Agenda
        rango="semana"
        setRango={() => undefined}
        eventos={[
          {
            id: 1,
            fechaHora: "2025-01-13T15:00:00Z",
            nombre: "Primer anuncio",
            tipo: "macro",
            importancia: 3,
          },
          {
            id: 2,
            fechaHora: "2025-01-13T18:00:00Z",
            nombre: "Segundo anuncio",
            tipo: "macro",
            importancia: 2,
          },
          {
            id: 3,
            fechaHora: "2025-01-14T15:00:00Z",
            nombre: "Anuncio del jueves",
            tipo: "macro",
            importancia: 1,
          },
        ]}
      />,
    )
    expect(screen.getByRole("heading", { name: "Lunes 13 ene." })).toBeInTheDocument()
    expect(screen.getByRole("heading", { name: "Martes 14 ene." })).toBeInTheDocument()
    expect(container.querySelectorAll(".agenda-day")).toHaveLength(2)
  })

  it("explica el siguiente anuncio cuando el periodo de Agenda está vacío", () => {
    const siguiente = {
      id: 9,
      fechaHora: "2026-12-22T15:00:00Z",
      nombre: "Decisión de tasas",
      tipo: "fed",
      importancia: 3,
      fueraDelPeriodo: true,
    }
    render(<Agenda rango="hoy" setRango={() => undefined} eventos={[siguiente]} />)
    expect(
      screen.getByText(/No hay anuncios importantes en los próximos 3 días/),
    ).toBeInTheDocument()
    expect(screen.getByText(/El siguiente es el .*Decisión de tasas/)).toBeInTheDocument()
  })

  it("no repite la etiqueta de impacto en el análisis", () => {
    expect(sinEtiqueta("Positiva para la bolsa: los datos suben.")).toBe("Los datos suben.")
    expect(sinEtiqueta("Efecto incierto: sin dirección.")).toBe("Sin dirección.")
    expect(sinEtiqueta("Una menor inflación ayuda.")).toBe("Una menor inflación ayuda.")
  })

  it("muestra noticias importantes, todas y el estado vacío", async () => {
    const user = userEvent.setup()
    render(<Noticias noticias={await datosEjemplo.noticias()} />)
    expect(screen.getAllByText("Importante")).toHaveLength(2)
    expect(screen.getByText("Positiva para la bolsa")).toBeInTheDocument()
    expect(screen.getByText("Negativa para la bolsa")).toBeInTheDocument()
    expect(screen.getAllByText("Cómo podría afectar").length).toBeGreaterThan(0)
    await user.click(screen.getByRole("tab", { name: "Todas" }))
    expect(screen.getByText(/empresas tecnológicas/i)).toBeInTheDocument()

    const vacia = within(render(<Noticias noticias={[]} />).container)
    expect(vacia.getByText("Ánimo del día")).toBeInTheDocument()
    expect(vacia.getByText("Aún no hay noticias de hoy")).toBeInTheDocument()
    expect(
      vacia.getByText("No hubo noticias de alto impacto en los últimos 3 días."),
    ).toBeInTheDocument()
  })

  it("muestra en Hoy el resumen de noticias importantes", async () => {
    const datos = await datosEjemplo.hoy("VOO")
    render(
      <Hoy
        datos={datos}
        explicacion={await datosEjemplo.explicacion(datos.premarket.id)}
        noticias={await datosEjemplo.noticias()}
      />,
    )
    expect(screen.getByText(/2 noticias importantes hoy/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Ver todas las noticias →" })).toBeInTheDocument()
  })

  it("muestra horas de Nueva York y Lima", () => {
    const horas = formatoHoras("2026-12-14T13:30:00Z")
    expect(horas.et).toContain("08:30")
    expect(horas.lima).toContain("08:30")
  })

  it("el selector cambia entre VOO y futuros del S&P", async () => {
    const user = userEvent.setup()
    render(<App />)
    expect(await screen.findByText("Cómo abre")).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Futuros S&P" }))
    expect(await screen.findByText("Cómo abre")).toBeInTheDocument()
  })

  it("al volver a una pantalla la muestra al instante y sin conexión conserva lo guardado", async () => {
    vaciarCache()
    const user = userEvent.setup()
    render(<App />)
    await screen.findByText("Cómo abre")
    await user.click(screen.getByRole("button", { name: "Agenda" }))
    const fallo = vi.spyOn(fuenteDatos, "hoy").mockRejectedValue(new Error("sin red"))
    await user.click(screen.getByRole("button", { name: "Hoy" }))
    expect(screen.getByText("Cómo abre")).toBeInTheDocument()
    expect(screen.queryByLabelText("Cargando")).not.toBeInTheDocument()
    expect(await screen.findByText(/No se pudo actualizar\. Datos de las/)).toBeInTheDocument()
    expect(screen.getByText("Cómo abre")).toBeInTheDocument()
    fallo.mockRestore()
  })

  it("abre Noticias cuando la URL lo indica", async () => {
    window.history.pushState({}, "", "?pestana=noticias")
    render(<App />)
    expect(await screen.findByRole("heading", { name: "Noticias" })).toBeInTheDocument()
    window.history.pushState({}, "", "/")
  })
})
