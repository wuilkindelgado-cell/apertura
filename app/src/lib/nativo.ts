import { Capacitor } from "@capacitor/core"

/** Repositorio público donde se publica cada versión firmada de la APK. */
export const REPOSITORIO = "wuilkindelgado-cell/apertura"
/** Enlace fijo: siempre descarga la última versión publicada. */
export const ENLACE_APK = `https://github.com/${REPOSITORIO}/releases/latest/download/oraculo.apk`
export const ENLACE_WEB = "https://apertura-five.vercel.app"

/** Número de compilación que el CI inyecta al construir la APK (`VITE_APP_VERSION`, p. ej. "1.12"). */
export const VERSION_APP: string = import.meta.env.VITE_APP_VERSION ?? "dev"

export function esApp() {
  return Capacitor.isNativePlatform()
}

/** Convierte "1.12" o "app-v1.12" en un número comparable; undefined si no es una versión. */
export function numeroVersion(texto: string): number | undefined {
  const partes = /(\d+)\.(\d+)$/.exec(texto)
  return partes ? Number(partes[1]) * 100_000 + Number(partes[2]) : undefined
}

/** Consulta la última versión publicada; devuelve su nombre solo si es más nueva que la instalada. */
export async function buscarVersionNueva(
  actual = VERSION_APP,
  obtener: typeof fetch = fetch,
): Promise<string | undefined> {
  const instalada = numeroVersion(actual)
  if (instalada === undefined) return undefined
  try {
    const respuesta = await obtener(`https://api.github.com/repos/${REPOSITORIO}/releases/latest`, {
      headers: { Accept: "application/vnd.github+json" },
    })
    if (!respuesta.ok) return undefined
    const { tag_name: etiqueta } = (await respuesta.json()) as { tag_name?: string }
    const publicada = etiqueta ? numeroVersion(etiqueta) : undefined
    return publicada !== undefined && publicada > instalada
      ? etiqueta!.replace(/^app-v/, "")
      : undefined
  } catch {
    return undefined
  }
}
