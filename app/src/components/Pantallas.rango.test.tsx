import { render, screen } from "@testing-library/react"

import { Hoy } from "./Pantallas"
import type { HoyDatos } from "@/lib/datos"

const datos: HoyDatos = {
  activo: "VOO",
  premarket: {
    id: 1,
    activo: "VOO",
    fecha: "2026-12-14",
    momento: "premarket",
    probAlza: 0.6,
    direccion: "alza",
    confianza: "media",
    variacionEsperadaPct: 0,
    rangoBajoPct: -1,
    rangoAltoPct: 1,
    explicacion: "",
  },
  nocturna: {
    id: 2,
    activo: "VOO",
    fecha: "2026-12-15",
    momento: "nocturna",
    probAlza: 0.5,
    direccion: "neutral",
    confianza: "baja",
    variacionEsperadaPct: 0,
    rangoBajoPct: -1,
    rangoAltoPct: 1,
    explicacion: "",
  },
  metodo: "",
  aciertoHistorico: 0.8,
  mercados: [],
  rango: {
    fecha: "2026-12-14",
    momento: "premarket",
    precioReferencia: 500,
    rangoEsperadoPct: 1.2,
    caidaP20Pct: -1.1,
    subidaP80Pct: 0.9,
    precioCompra: 494.5,
    precioBajo: 494.5,
    precioAlto: 504.5,
    evento: "empleo",
    multiplicadorEvento: 1.15,
  },
}

it("muestra el rango y la orden límite", () => {
  render(<Hoy datos={datos} explicacion={{ texto: "", factores: [], noticias: [] }} />)
  expect(screen.getByText(/Rango de/)).toBeInTheDocument()
  expect(screen.getByText("Para comprar más barato")).toBeInTheDocument()
  expect(screen.getByText(/Día de empleo/)).toBeInTheDocument()
})
