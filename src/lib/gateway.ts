// Cliente HTTP do Ocular Gateway (adapter temporário em Readdy Backend).
//
// IMPORTANTE: o frontend NÃO implementa autenticação de connector. Ele apenas
// envia o token ao Gateway, que valida server-side. Toda autoridade M2M
// (validação de token, resolução de connector_id/organization_id) vive no backend.

import type { GatewayErrorEnvelope } from "@/types/gateway";

const SUPABASE_URL = import.meta.env.VITE_PUBLIC_SUPABASE_URL as string;
const ANON_KEY = import.meta.env.VITE_PUBLIC_SUPABASE_ANON_KEY as string;

export const GATEWAY_CONNECTOR_SLUG = "gateway-connector-api";
export const GATEWAY_ADMIN_SLUG = "gateway-admin";
export const GATEWAY_CONNECTOR_BASE = `${SUPABASE_URL}/functions/v1/${GATEWAY_CONNECTOR_SLUG}`;
export const GATEWAY_API_VERSION = "v1";

// Erro padronizado do Gateway (código estável + mensagem + rastreabilidade).
export class GatewayError extends Error {
  code: string;

  status: number;

  requestId?: string;

  correlationId?: string;

  constructor(
    code: string,
    message: string,
    status: number,
    requestId?: string,
    correlationId?: string
  ) {
    super(message);
    this.name = "GatewayError";
    this.code = code;
    this.status = status;
    this.requestId = requestId;
    this.correlationId = correlationId;
  }
}

export function isGatewayError(err: unknown): err is GatewayError {
  return err instanceof GatewayError;
}

/** Correlation ID de uma operação distribuída (request_id é gerado no Gateway). */
export function newCorrelationId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
}

// Mensagens amigáveis para nunca expor erro técnico cru ao usuário.
const FRIENDLY: Record<string, string> = {
  CONNECTOR_UNAUTHORIZED: "Credencial do connector inválida ou ausente.",
  CONNECTOR_REVOKED: "Esta credencial foi revogada e não é mais aceita.",
  CONNECTOR_DISABLED: "O connector está desativado ou não existe mais.",
  INVALID_REQUEST: "A requisição enviada é inválida. Verifique os campos.",
  IDEMPOTENCY_CONFLICT: "Conflito de idempotência para esta chave.",
  SESSION_NOT_FOUND: "Sessão de ingestão não encontrada.",
  DATABASE_UNAVAILABLE: "O serviço está temporariamente indisponível. Tente novamente.",
  INTERNAL_ERROR: "Ocorreu um erro inesperado no Gateway.",
  UNAUTHENTICATED: "Sessão expirada. Faça login novamente.",
  FORBIDDEN: "Você não tem permissão para executar esta operação.",
  NOT_FOUND: "Recurso não encontrado.",
};

export function gatewayErrorMessage(
  err: unknown,
  fallback = "Não foi possível concluir a operação no Gateway."
): string {
  if (isGatewayError(err)) return FRIENDLY[err.code] ?? err.message ?? fallback;
  if (err instanceof Error && err.message) return err.message;
  return fallback;
}

interface ConnectorCallOptions {
  /** Token de ingestão do connector (Bearer). */
  token: string;
  /** Caminho relativo, ex.: "/api/v1/connectors/heartbeat". */
  path: string;
  method?: "GET" | "POST";
  body?: unknown;
  idempotencyKey?: string;
}

/**
 * Chama a Connector API como um connector faria (Bearer token + Idempotency-Key).
 * Usado pelo simulador de connector do admin — mantém a validação M2M no backend.
 */
export async function connectorCall<T>(opts: ConnectorCallOptions): Promise<T> {
  const correlationId = newCorrelationId();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    apikey: ANON_KEY,
    Authorization: `Bearer ${opts.token}`,
    "X-Correlation-ID": correlationId,
  };
  if (opts.idempotencyKey) headers["Idempotency-Key"] = opts.idempotencyKey;

  let response: Response;
  try {
    response = await fetch(`${GATEWAY_CONNECTOR_BASE}${opts.path}`, {
      method: opts.method ?? "POST",
      headers,
      body: opts.body != null ? JSON.stringify(opts.body) : undefined,
    });
  } catch {
    throw new GatewayError(
      "DATABASE_UNAVAILABLE",
      "Não foi possível contatar o Gateway.",
      0,
      undefined,
      correlationId
    );
  }

  const responseText = await response.text();
  let parsed: unknown = null;
  try {
    parsed = responseText ? JSON.parse(responseText) : null;
  } catch {
    parsed = null;
  }

  if (!response.ok) {
    const encoded = (parsed as GatewayErrorEnvelope | null)?.error;
    throw new GatewayError(
      encoded?.code ?? `HTTP_${response.status}`,
      encoded?.message ?? "Gateway request failed.",
      response.status,
      encoded?.requestId,
      encoded?.correlationId ?? correlationId
    );
  }

  return parsed as T;
}