// ─────────────────────────────────────────────────────────────
// OCULAR API CLIENT — cliente HTTP central do Ocular Python Viewer API.
//
// Contrato: gateway/docs/VIEWER_API_CONTRACT.md (v1, Sprint 04E-A)
//   • Autenticação: Authorization: Bearer <JWT Supabase Auth>
//   • Tenant: X-Organization-ID (somente quando o usuário tem >1 organização)
//   • Rastreabilidade: X-Request-ID + X-Correlation-ID
//   • Erros: envelope { error: { code, message, requestId, correlationId } }
//
// Componentes React NUNCA montam fetch manualmente — tudo passa por aqui.
// Nunca logar JWT, signed URL ou PHI.
// ─────────────────────────────────────────────────────────────

import { supabase } from "@/lib/supabase";
import type { ApiErrorEnvelope } from "@/types/viewerApi";

// §1 — Configuração por ambiente. Nunca hardcode host/IP/porta.
// Base da API Python (ex.: http://127.0.0.1:8000 no Local Lab, ou o host de produção).
const env = import.meta.env as Record<string, string | undefined>;
const RAW_BASE = (env.VITE_PUBLIC_GATEWAY_URL ?? "").trim().replace(/\/+$/, "");

export const OCULAR_API_PREFIX = "/api/v1";

/** O gateway Python está configurado neste ambiente? */
export function ocularGatewayConfigured(): boolean {
  return RAW_BASE.length > 0;
}

/** Base URL configurada (vazia quando não configurado). Não expõe segredo. */
export function ocularGatewayBaseUrl(): string {
  return RAW_BASE;
}

export function newCorrelationId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
}

// §5/§8 — Erro padronizado do Viewer API (códigos reais do contrato).
export class OcularApiError extends Error {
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
    this.name = "OcularApiError";
    this.code = code;
    this.status = status;
    this.requestId = requestId;
    this.correlationId = correlationId;
  }
}

export function isOcularApiError(err: unknown): err is OcularApiError {
  return err instanceof OcularApiError;
}

export function isAbortError(err: unknown): boolean {
  return err instanceof DOMException && err.name === "AbortError";
}

// Mensagens de UI — nunca expõe stack trace nem detalhe técnico.
const FRIENDLY: Record<string, string> = {
  UNAUTHENTICATED: "Sessão expirada. Faça login novamente.",
  FORBIDDEN: "Você não tem permissão para acessar estas imagens.",
  NOT_FOUND: "Recurso não encontrado.",
  INVALID_REQUEST: "Requisição inválida.",
  DATABASE_UNAVAILABLE: "O serviço de imagens está temporariamente indisponível.",
  INTERNAL_ERROR: "Ocorreu um erro inesperado no serviço de imagens.",
  GATEWAY_NOT_CONFIGURED: "O serviço de imagens (Viewer API) não está configurado neste ambiente.",
  NETWORK_ERROR: "Falha de conexão com o serviço de imagens.",
};

export function ocularApiErrorMessage(
  err: unknown,
  fallback = "Não foi possível carregar as imagens."
): string {
  if (isOcularApiError(err)) return FRIENDLY[err.code] ?? err.message ?? fallback;
  if (err instanceof Error && err.message) return err.message;
  return fallback;
}

// ─────────────────────────────────────────────────────────────
// Tenant context (§1) — a organização autoritativa vem do backend
// (`org_members`), nunca do payload do cliente. Só enviamos X-Organization-ID
// quando o usuário realmente pertence a mais de uma organização.
// ─────────────────────────────────────────────────────────────

let orgContextResolved: string | null | undefined;

async function resolveOrganizationHeader(): Promise<string | null> {
  if (orgContextResolved !== undefined) return orgContextResolved;
  try {
    const { data, error } = await supabase
      .from("org_members")
      .select("organization_id")
      .order("created_at", { ascending: true });
    if (error || !data || data.length <= 1) {
      // 0 ou 1 membership: o backend resolve a organização sozinho.
      orgContextResolved = null;
      return null;
    }
    // Múltiplas memberships: envia a organização ativa (mecanismo existente).
    try {
      const { data: current } = await supabase.rpc("current_org_id");
      if (current) {
        orgContextResolved = current as string;
        return orgContextResolved;
      }
    } catch {
      // segue para o fallback
    }
    orgContextResolved = data[0].organization_id as string;
    return orgContextResolved;
  } catch {
    orgContextResolved = null;
    return null;
  }
}

export function resetOrganizationContextCache(): void {
  orgContextResolved = undefined;
}

// ─────────────────────────────────────────────────────────────
// Request core
// ─────────────────────────────────────────────────────────────

export interface OcularRequestOptions {
  method?: "GET" | "POST";
  query?: Record<string, string | number | boolean | null | undefined>;
  body?: unknown;
  signal?: AbortSignal;
  /** Correlation ID opcional (o Gateway gera se não vier). */
  correlationId?: string;
}

function buildUrl(path: string, query?: OcularRequestOptions["query"]): string {
  const url = `${RAW_BASE}${OCULAR_API_PREFIX}${path}`;
  if (!query) return url;
  const params = new URLSearchParams();
  Object.entries(query).forEach(([key, value]) => {
    if (value === null || value === undefined || value === "") return;
    params.set(key, String(value));
  });
  const qs = params.toString();
  return qs ? `${url}?${qs}` : url;
}

/**
 * Executa uma requisição JSON ao Viewer API.
 * §2/§3: injeta o JWT da sessão e o tenant context. §33: respeita AbortSignal.
 */
export async function ocularRequest<T>(
  path: string,
  options: OcularRequestOptions = {}
): Promise<T> {
  if (!ocularGatewayConfigured()) {
    throw new OcularApiError(
      "GATEWAY_NOT_CONFIGURED",
      "Viewer API não configurada.",
      0
    );
  }

  let token: string | null = null;
  try {
    const { data } = await supabase.auth.getSession();
    token = data.session?.access_token ?? null;
  } catch {
    token = null;
  }
  if (!token) {
    throw new OcularApiError("UNAUTHENTICATED", "Sessão não encontrada.", 401);
  }

  const correlationId = options.correlationId ?? newCorrelationId();
  const orgId = await resolveOrganizationHeader();

  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
    Accept: "application/json",
    "X-Correlation-ID": correlationId,
  };
  if (orgId) headers["X-Organization-ID"] = orgId;
  if (options.body !== undefined) headers["Content-Type"] = "application/json";

  let response: Response;
  try {
    response = await fetch(buildUrl(path, options.query), {
      method: options.method ?? "GET",
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
      cache: "no-store",
    });
  } catch (err) {
    if (isAbortError(err)) throw err;
    throw new OcularApiError("NETWORK_ERROR", "Falha de rede.", 0, undefined, correlationId);
  }

  const responseText = await response.text();
  let parsed: unknown = null;
  try {
    parsed = responseText ? JSON.parse(responseText) : null;
  } catch {
    parsed = null;
  }

  if (!response.ok) {
    const envelope = (parsed as ApiErrorEnvelope | null)?.error;
    throw new OcularApiError(
      envelope?.code ?? `HTTP_${response.status}`,
      envelope?.message ?? "Viewer API request failed.",
      response.status,
      envelope?.requestId,
      envelope?.correlationId ?? correlationId
    );
  }

  return parsed as T;
}