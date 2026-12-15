import { Component, type ReactNode } from "react"
import { ErrorDatos } from "@/components/Pantallas"

// Error Boundary: si una pantalla falla al dibujarse, muestra el error en vez de dejar toda la app en blanco.
export class ErrorPantalla extends Component<{ children: ReactNode }, { error?: Error }> {
  state: { error?: Error } = {}
  static getDerivedStateFromError(error: Error) {
    return { error }
  }
  render() {
    return this.state.error ? <ErrorDatos error={this.state.error.message} /> : this.props.children
  }
}
