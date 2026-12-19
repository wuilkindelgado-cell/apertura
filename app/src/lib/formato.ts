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

/**
 * Dice si la señal mostrada es de hoy (hora de Nueva York).
 * - "al-dia": la señal es de hoy, o hoy no es día hábil.
 * - "pendiente": es día hábil, antes de las 9:30 ET, y la de hoy aún no sale (normal).
 * - "faltante": es día hábil, ya pasaron las 9:30 ET y no hay señal de hoy (algo falló).
 * Una fila "nocturna" de hoy aún no es la señal: cuenta como pendiente o faltante.
 * No conoce los feriados: un feriado se verá como "faltante".
 */
export function estadoSenal(
  fechaSenal: string,
  ahora: Date,
  momento: "nocturna" | "premarket" = "premarket",
): "al-dia" | "pendiente" | "faltante" {
  const partes = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", {
      timeZone: "America/New_York",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      weekday: "short",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    })
      .formatToParts(ahora)
      .map((parte) => [parte.type, parte.value]),
  )
  const hoy = `${partes.year}-${partes.month}-${partes.day}`
  const esSenal = fechaSenal > hoy || (fechaSenal === hoy && momento === "premarket")
  if (esSenal || partes.weekday === "Sat" || partes.weekday === "Sun") return "al-dia"
  const minutos = (Number(partes.hour) % 24) * 60 + Number(partes.minute)
  return minutos < 9 * 60 + 30 ? "pendiente" : "faltante"
}
