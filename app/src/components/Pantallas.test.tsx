import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { Agenda, Ajustes, Hoy, Noticias, Resultados, sinEtiqueta } from "./Pantallas"
import { datosEjemplo } from "@/lib/datos"
import { formatoHoras } from "@/lib/formato"
import App from "@/App"

describe("pantallas", () => {
  it("renderiza Hoy con la frase y aviso legal", async () => {
    const datos = await datosEjemplo.hoy("VOO")
    render(<Hoy datos={datos} explicacion={await datosEjemplo.explicacion(datos.premarket.id)} />)
    expect(screen.getByText("Probablemente SUBA")).toBeInTheDocument()
    expect(screen.getByText("Esto no es asesoría financiera.")).toBeInTheDocument()
  })

  it("renderiza Resultados con operaciones", async () => {
    render(
      <Resultados
        historial={await datosEjemplo.historial("VOO")}
        simulacion={await datosEjemplo.simulacion("VOO")}
      />,
    )
    expect(screen.getByRole("heading", { name: "Resultados" })).toBeInTheDocument()
    expect(screen.getByText(/Con \$10 000 ficticios hoy tendrías/)).toBeInTheDocument()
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

    render(<Noticias noticias={[]} />)
    expect(
      screen.getByText("No hubo noticias de alto impacto en los últimos 3 días."),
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
    expect(screen.getByRole("button", { name: "Ver noticias →" })).toBeInTheDocument()
  })

  it("muestra horas de Nueva York y Lima", () => {
    const horas = formatoHoras("2026-12-14T13:30:00Z")
    expect(horas.et).toContain("08:30")
    expect(horas.lima).toContain("08:30")
  })

  it("el selector cambia entre VOO y futuros del S&P", async () => {
    const user = userEvent.setup()
    render(<App />)
    expect(
      await screen.findByText(/Movimiento esperado: entre \+0.1 % y \+0.5 %/),
    ).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Futuros S&P" }))
    expect(
      await screen.findByText(/Movimiento esperado: entre \+0.1 % y \+0.48 %/),
    ).toBeInTheDocument()
  })

  it("abre Noticias cuando la URL lo indica", async () => {
    window.history.pushState({}, "", "?pestana=noticias")
    render(<App />)
    expect(await screen.findByRole("heading", { name: "Noticias" })).toBeInTheDocument()
    window.history.pushState({}, "", "/")
  })
})
