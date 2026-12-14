export function formatoHoras(valor: string) {
  const fecha = new Date(valor)
  const opciones: Intl.DateTimeFormatOptions = { hour: "2-digit", minute: "2-digit", hour12: false }
  return {
    et: new Intl.DateTimeFormat("es-PE", { ...opciones, timeZone: "America/New_York" }).format(
      fecha,
    ),
    lima: new Intl.DateTimeFormat("es-PE", { ...opciones, timeZone: "America/Lima" }).format(fecha),
  }
}

export function primeraMayuscula(texto: string) {
  return texto.charAt(0).toUpperCase() + texto.slice(1)
}
