import { Share } from "@capacitor/share"
import { ENLACE_APK, ENLACE_WEB, esApp } from "@/lib/nativo"

export const TEXTO_COMPARTIR =
  "Oráculo Bursátil: cada mañana predice cómo abre y cómo cierra la bolsa de EE. UU. (VOO), " +
  "con su porcentaje de acierto real. App Android: " +
  ENLACE_APK +
  " · Web: " +
  ENLACE_WEB

/** Abre el menú de compartir del celular; si no existe, copia el texto. Devuelve qué hizo. */
export async function compartirOraculo(): Promise<"compartido" | "copiado" | "cancelado"> {
  try {
    if (esApp()) {
      await Share.share({ title: "Oráculo Bursátil", text: TEXTO_COMPARTIR })
      return "compartido"
    }
    if (typeof navigator.share === "function") {
      await navigator.share({ title: "Oráculo Bursátil", text: TEXTO_COMPARTIR })
      return "compartido"
    }
    await navigator.clipboard.writeText(TEXTO_COMPARTIR)
    return "copiado"
  } catch {
    return "cancelado"
  }
}
