import { crearFuenteDatos, datosEjemplo } from "."

describe("selección de fuente de datos", () => {
  it("usa datos de ejemplo sin variables de Supabase", () => {
    expect(crearFuenteDatos({})).toBe(datosEjemplo)
  })
  it("crea la fuente Supabase cuando existen ambas variables", () => {
    expect(
      crearFuenteDatos({
        VITE_SUPABASE_URL: "https://ejemplo.supabase.co",
        VITE_SUPABASE_PUBLISHABLE_KEY: "clave-publica",
      }),
    ).not.toBe(datosEjemplo)
  })
  it("cambiar de VOO a ES cambia los datos", async () => {
    const voo = await datosEjemplo.hoy("VOO")
    const es = await datosEjemplo.hoy("ES=F")
    expect(voo.activo).toBe("VOO")
    expect(es.activo).toBe("ES=F")
    expect(voo.premarket.id).not.toBe(es.premarket.id)
  })
})
