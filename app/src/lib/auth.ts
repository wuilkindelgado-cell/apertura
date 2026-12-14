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

export function sesionInicial(): Promise<Session | null> {
  return supabaseAuth
    ? supabaseAuth.auth.getSession().then(({ data }) => data.session)
    : Promise.resolve(null)
}
