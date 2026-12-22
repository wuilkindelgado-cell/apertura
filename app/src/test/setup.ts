import "@testing-library/jest-dom/vitest"
import { beforeEach } from "vitest"

// La bienvenida se prueba aparte: en el resto de pruebas la app arranca como si ya se hubiera visto.
beforeEach(() => localStorage.setItem("oraculo:bienvenida:v1", "si"))
