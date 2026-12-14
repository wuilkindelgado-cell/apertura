import { render, screen } from "@testing-library/react"
import { Ajustes, Calendario, Explicacion, Historial, Hoy, Simulacion } from "./Pantallas"
import { datosEjemplo } from "@/lib/datos"
import { formatoHoras } from "@/lib/formato"
import App from "@/App"
import userEvent from "@testing-library/user-event"

describe("pantallas", () => {
  it("renderiza Hoy con la fuente y aviso legal", async () => {
    render(<Hoy datos={await datosEjemplo.hoy("VOO")} irAExplicacion={() => undefined} />)
    expect(screen.getByText("Señal: futuros ES (variación nocturna)")).toBeInTheDocument()
    expect(screen.getByText("No es asesoría financiera.")).toBeInTheDocument()
  })
  it("renderiza explicación, historial y simulación", async () => {
    render(
      <>
        <Explicacion datos={await datosEjemplo.explicacion(101)} />
        <Historial datos={await datosEjemplo.historial("VOO")} />
        <Simulacion datos={await datosEjemplo.simulacion("VOO")} />
      </>,
    )
    expect(screen.getByRole("heading", { name: "Explicación" })).toBeInTheDocument()
    expect(screen.getByRole("heading", { name: "Historial" })).toBeInTheDocument()
    expect(screen.getByRole("heading", { name: "Simulación" })).toBeInTheDocument()
  })
  it("explica cuándo no hay operaciones simuladas", () => {
    render(
      <Simulacion
        datos={{ capitalInicial: 10000, valorActual: 10000, evolucion: [], operaciones: [] }}
      />,
    )
    expect(
      screen.getByText("La simulación empieza con la próxima predicción nocturna."),
    ).toBeInTheDocument()
  })
  it("renderiza calendario y ajustes", async () => {
    render(
      <>
        <Calendario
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
    expect(screen.getByRole("heading", { name: "Calendario" })).toBeInTheDocument()
    expect(screen.getByRole("heading", { name: "Ajustes" })).toBeInTheDocument()
  })
  it("muestra horas de ET y Lima", () => {
    const horas = formatoHoras("2026-12-14T13:30:00Z")
    expect(horas.et).toContain("08:30")
    expect(horas.lima).toContain("08:30")
  })
  it("el selector cambia entre VOO y futuros ES", async () => {
    const user = userEvent.setup()
    render(<App />)
    expect(await screen.findByText("Centro +0.3 %")).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Futuros ES" }))
    expect(await screen.findByText("Centro +0.28 %")).toBeInTheDocument()
  })
})
