import { clienteSupabase, type AjustesDatos } from "@/lib/datos"

export type EstadoAvisos =
  "no-soportado" | "ios-sin-instalar" | "bloqueado" | "activos" | "inactivos"

const clavePublica = import.meta.env.VITE_VAPID_PUBLIC_KEY

export function soportaPush() {
  return (
    typeof navigator !== "undefined" &&
    "serviceWorker" in navigator &&
    "PushManager" in window &&
    "Notification" in window
  )
}

export function esIOSSinInstalar() {
  if (typeof navigator === "undefined" || typeof window === "undefined") return false
  const esIos = /iPad|iPhone|iPod/.test(navigator.userAgent)
  const instalado =
    window.matchMedia("(display-mode: standalone)").matches ||
    Boolean((navigator as Navigator & { standalone?: boolean }).standalone)
  return esIos && !instalado
}

function urlBase64ToUint8Array(valor: string) {
  const base64 = valor.replace(/-/g, "+").replace(/_/g, "/")
  const relleno = "=".repeat((4 - (base64.length % 4)) % 4)
  const binario = atob(base64 + relleno)
  return Uint8Array.from(binario, (caracter) => caracter.charCodeAt(0))
}

function validarDisponibilidad() {
  // En iPhone, Safari solo ofrece avisos cuando la app está agregada a inicio: se revisa primero.
  if (esIOSSinInstalar()) {
    throw new Error("Agrega Apertura a la pantalla de inicio para recibir avisos en iPhone.")
  }
  if (!soportaPush() || !clavePublica || !clienteSupabase) {
    throw new Error("Los avisos todavía no están disponibles en este celular.")
  }
}

async function registro() {
  return navigator.serviceWorker.ready
}

async function guardarDispositivo(suscripcion: PushSubscription, avisos: AjustesDatos["avisos"]) {
  if (!clienteSupabase) throw new Error("Los avisos todavía no están disponibles en este celular.")
  const claves = suscripcion.toJSON().keys
  const { error } = await clienteSupabase.rpc("registrar_dispositivo", {
    p_endpoint: suscripcion.endpoint,
    p_p256dh: claves?.p256dh,
    p_auth: claves?.auth,
    p_avisos: {
      senal: avisos.premarket,
      noticias: avisos.noticias,
      resultado: avisos.resultado,
      nocturna: avisos.nocturna,
    },
  })
  if (error) throw error
}

/** Esta función se llama únicamente desde un clic en el botón de Ajustes. */
export async function activarAvisos(avisos: AjustesDatos["avisos"]) {
  validarDisponibilidad()
  const permiso = await Notification.requestPermission()
  if (permiso !== "granted") return
  const registroActivo = await registro()
  const suscripcion =
    (await registroActivo.pushManager.getSubscription()) ??
    (await registroActivo.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: urlBase64ToUint8Array(clavePublica!),
    }))
  await guardarDispositivo(suscripcion, avisos)
}

export async function actualizarAvisos(avisos: AjustesDatos["avisos"]) {
  if (!soportaPush() || !clavePublica || !clienteSupabase) return
  const suscripcion = await (await registro()).pushManager.getSubscription()
  if (suscripcion) await guardarDispositivo(suscripcion, avisos)
}

export async function desactivarAvisos() {
  if (!soportaPush() || !clienteSupabase) return
  const suscripcion = await (await registro()).pushManager.getSubscription()
  if (!suscripcion) return
  const endpoint = suscripcion.endpoint
  await suscripcion.unsubscribe()
  const { error } = await clienteSupabase.rpc("borrar_dispositivo", { p_endpoint: endpoint })
  if (error) throw error
}

export async function estadoAvisos(): Promise<EstadoAvisos> {
  // En iPhone sin instalar no existe PushManager: hay que explicar cómo instalarla.
  if (esIOSSinInstalar()) return "ios-sin-instalar"
  if (!soportaPush() || !clavePublica || !clienteSupabase) return "no-soportado"
  if (Notification.permission === "denied") return "bloqueado"
  const suscripcion = await (await registro()).pushManager.getSubscription()
  return suscripcion ? "activos" : "inactivos"
}
