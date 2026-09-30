// Padroniza o tratamento de erros para nunca expor mensagens técnicas cruas
// do backend ao usuário final. Em desenvolvimento, loga os detalhes no console.

const FRIENDLY: Record<string, string> = {
  "23505": "Este registro já existe. Verifique os dados e tente novamente.",
  "23503": "Não foi possível concluir: registro relacionado não encontrado.",
  "42501": "Você não tem permissão para executar esta operação.",
  PGRST116: "Registro não encontrado.",
};

export function toUserMessage(
  error: unknown,
  fallback = "Não foi possível concluir a operação. Tente novamente."
): string {
  if (import.meta.env.DEV) {
    // Detalhes apenas em desenvolvimento.
    // eslint-disable-next-line no-console
    console.error("[clinical-core]", error);
  }

  if (error && typeof error === "object") {
    const code = (error as { code?: string }).code;
    if (code && FRIENDLY[code]) return FRIENDLY[code];
  }

  return fallback;
}