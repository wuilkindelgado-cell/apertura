import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { Bienvenida, bienvenidaVista } from "@/components/Bienvenida"

describe("bienvenida", () => {
  it("recorre los tres pasos y no vuelve a salir", async () => {
    localStorage.removeItem("oraculo:bienvenida:v1")
    const user = userEvent.setup()
    let terminada = false
    render(<Bienvenida alTerminar={() => (terminada = true)} />)
    expect(screen.getByRole("dialog", { name: "Hola, soy Oráculo" })).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Siguiente" }))
    await user.click(screen.getByRole("button", { name: "Siguiente" }))
    expect(screen.getByText(/no una recomendación para invertir/)).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Empezar" }))
    expect(terminada).toBe(true)
    expect(bienvenidaVista()).toBe(true)
  })
})
