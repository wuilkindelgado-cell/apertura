import { clienteSupabase } from "@/lib/datos"

export type TipoAlerta = "bajo" | "alto" | "compra" | "movimiento"

export interface AlertaPrecio {
  id: number
  tipo: TipoAlerta
  umbral: number | null
  activa: boolean
  ultima_vez: string | null
}

async function endpointActual(): Promise<string> {
  if (!clienteSupabase || !navigator.serviceWorker) {
    throw new Error("Activa los avisos primero.")
  }
  const suscripcion = await (await navigator.serviceWorker.ready).pushManager.getSubscription()
  if (!suscripcion) throw new Error("Activa los avisos primero.")
  return suscripcion.endpoint
}

export async function listarAlertas(): Promise<AlertaPrecio[]> {
  if (!clienteSupabase) throw new Error("Activa los avisos primero.")
  const { data, error } = await clienteSupabase.rpc("listar_alertas", {
    p_endpoint: await endpointActual(),
  })
  if (error) throw error
  return (data ?? []) as AlertaPrecio[]
}

export async function guardarAlerta(tipo: TipoAlerta, umbral?: number): Promise<number> {
  if (!clienteSupabase) throw new Error("Activa los avisos primero.")
  if (tipo !== "compra" && (!Number.isFinite(umbral) || (umbral ?? 0) <= 0)) {
    throw new Error("El valor debe ser mayor que cero.")
  }
  const { data, error } = await clienteSupabase.rpc("guardar_alerta", {
    p_endpoint: await endpointActual(),
    p_tipo: tipo,
    p_umbral: tipo === "compra" ? null : umbral,
  })
  if (error) throw error
  return data as number
}

export async function borrarAlerta(id: number): Promise<void> {
  if (!clienteSupabase) throw new Error("Activa los avisos primero.")
  const { error } = await clienteSupabase.rpc("borrar_alerta", {
    p_endpoint: await endpointActual(),
    p_id: id,
  })
  if (error) throw error
}

function precio(umbral: number | null) {
  return `$${Number(umbral ?? 0).toLocaleString("es-ES", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`
}

export function textoAlerta(alerta: Pick<AlertaPrecio, "tipo" | "umbral">): string {
  switch (alerta.tipo) {
    case "bajo":
      return `Si VOO baja a ${precio(alerta.umbral)}`
    case "alto":
      return `Si VOO sube a ${precio(alerta.umbral)}`
    case "compra":
      return "Si llega al precio para comprar barato (cada día)"
    case "movimiento":
      return `Si se mueve más de ${Number(alerta.umbral).toLocaleString("es-ES")} % en el día`
  }
}
