import { supabase } from "@/lib/supabase";
import type { User } from "@supabase/supabase-js";

/**
 * Garante que o usuário autenticado possua uma linha em `profiles`.
 * Usado após login/cadastro para manter o perfil clínico sempre existente.
 */
export async function ensureProfile(user: User) {
  try {
    const { data: existing } = await supabase
      .from("profiles")
      .select("id")
      .eq("id", user.id)
      .maybeSingle();

    if (existing) return;

    const meta = (user.user_metadata ?? {}) as Record<string, unknown>;
    await supabase.from("profiles").upsert({
      id: user.id,
      full_name: (meta.full_name as string) || user.email?.split("@")[0] || "",
      role: (meta.role as string) || "medico",
      crm: (meta.crm as string) || null,
      clinic: (meta.clinic as string) || null,
    });
  } catch {
    // Nunca bloqueia o login caso o perfil não consiga ser criado.
  }
}

/** Traduz mensagens de erro do backend de autenticação para português. */
export function translateAuthError(message: string): string {
  const m = message.toLowerCase();
  if (m.includes("invalid login credentials") || m.includes("invalid_credentials")) {
    return "E-mail ou senha incorretos.";
  }
  if (m.includes("email not confirmed")) {
    return "Confirme seu e-mail antes de entrar.";
  }
  if (m.includes("already registered") || m.includes("already exists")) {
    return "Este e-mail já está cadastrado.";
  }
  if (m.includes("password") && m.includes("weak")) {
    return "A senha é muito fraca. Use ao menos 6 caracteres.";
  }
  if (m.includes("rate limit")) {
    return "Muitas tentativas. Aguarde um instante e tente novamente.";
  }
  if (m.includes("network") || m.includes("fetch")) {
    return "Falha de conexão. Verifique sua internet.";
  }
  return "Não foi possível concluir. Tente novamente.";
}