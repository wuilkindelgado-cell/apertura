/**
 * Últimos datos de cada pantalla, en memoria y en el navegador. Permite mostrar algo al instante
 * mientras llega la versión nueva (patrón *stale-while-revalidate*).
 */
const PREFIJO = "oraculo:datos:"
// El nombre del archivo compilado cambia en cada versión: así nunca se leen datos con otra forma.
const VERSION = new URL(import.meta.url).pathname.split("/").pop() ?? "dev"
const DURACION_MAXIMA_MS = 24 * 60 * 60_000
const AVISAR_DESDE_MS = 5 * 60_000

interface Entrada {
  guardadoEn: number
  datos: unknown
}

const memoria = new Map<string, Entrada>()
const claveDe = (vista: string) => `${PREFIJO}${VERSION}:${vista}`

export function guardarEnCache(vista: string, datos: unknown, ahora = Date.now()) {
  const entrada: Entrada = { guardadoEn: ahora, datos }
  memoria.set(vista, entrada)
  try {
    for (const clave of Object.keys(localStorage))
      if (clave.startsWith(PREFIJO) && !clave.startsWith(`${PREFIJO}${VERSION}:`))
        localStorage.removeItem(clave)
    localStorage.setItem(claveDe(vista), JSON.stringify(entrada))
  } catch {
    // Navegación privada o espacio lleno: la memoria basta para esta visita.
  }
}

/** Devuelve los datos guardados; `antiguo` indica que conviene mostrar de qué hora son. */
export function leerDeCache(
  vista: string,
  ahora = Date.now(),
): (Entrada & { antiguo: boolean }) | undefined {
  let entrada = memoria.get(vista)
  if (!entrada) {
    try {
      entrada = JSON.parse(localStorage.getItem(claveDe(vista)) ?? "null") ?? undefined
    } catch {
      return undefined
    }
    if (entrada) memoria.set(vista, entrada)
  }
  if (!entrada || ahora - entrada.guardadoEn > DURACION_MAXIMA_MS) return undefined
  return { ...entrada, antiguo: ahora - entrada.guardadoEn > AVISAR_DESDE_MS }
}

export function vaciarCache() {
  memoria.clear()
  for (const clave of Object.keys(localStorage))
    if (clave.startsWith(PREFIJO)) localStorage.removeItem(clave)
}
