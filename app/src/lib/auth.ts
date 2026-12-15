import { createClient, type Session, type SupabaseClient } from "@supabase/supabase-js"

const url = import.meta.env.VITE_SUPABASE_URL
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY

export const supabaseAuth: SupabaseClient | null = url && key ? createClient(url, key) : null
export const usaSupabase = supabaseAuth !== null

export async function enviarEnlaceMagico(email: string) {
  if (!supabaseAuth) return
  const { error } = await supabaseAuth.auth.signInWithOtp({
    email,
    options: { shouldCreateUser: false, emailRedirectTo: window.location.origin },
  })
  if (error) throw error
}

/**
 * Valida el código numérico del mismo correo. Es la vía que funciona dentro del APK de Android:
 * el enlace del correo se abre en el navegador del teléfono, no en la app.
 */
export async function verificarCodigo(email: string, codigo: string) {
  if (!supabaseAuth) return
  const { error } = await supabaseAuth.auth.verifyOtp({
    email,
    token: codigo.replace(/\s/g, ""),
    type: "email",
  })
  if (error) throw error
}

export function sesionInicial(): Promise<Session | null> {
  return supabaseAuth
    ? supabaseAuth.auth.getSession().then(({ data }) => data.session)
    : Promise.resolve(null)
}
