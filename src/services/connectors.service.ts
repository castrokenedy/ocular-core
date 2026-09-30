import { supabase } from "@/lib/supabase";
import { GATEWAY_ADMIN_SLUG, GatewayError } from "@/lib/gateway";
import type {
  Connector,
  ConnectorCredential,
  ConnectorInput,
  IssuedCredential,
} from "@/types/connector";
import type {
  IssueCredentialResponse,
  RegisterConnectorResponse,
} from "@/types/gateway";

// ---------------------------------------------------------------------------
// Reads (admin observability): leitura org-scoped via RLS — nunca é M2M.
// ---------------------------------------------------------------------------

export async function listConnectors(): Promise<Connector[]> {
  const { data, error } = await supabase
    .from("connectors")
    .select("*")
    .order("created_at", { ascending: false });
  if (error) throw error;
  return (data ?? []) as Connector[];
}

export async function listCredentials(connectorId: string): Promise<ConnectorCredential[]> {
  const { data, error } = await supabase
    .from("connector_credentials")
    .select("*")
    .eq("connector_id", connectorId)
    .order("created_at", { ascending: false });
  if (error) throw error;
  return (data ?? []) as ConnectorCredential[];
}

// ---------------------------------------------------------------------------
// Writes (server-side authority): delegadas ao Ocular Gateway Admin API.
// O token é gerado e armazenado (só como hash) no backend, nunca no browser.
// ---------------------------------------------------------------------------

async function adminCall<T>(op: string, payload: Record<string, unknown> = {}): Promise<T> {
  const { data, error } = await supabase.functions.invoke(GATEWAY_ADMIN_SLUG, {
    body: { op, ...payload },
  });

  if (error) {
    // Tenta recuperar o erro estruturado do Gateway a partir do contexto da resposta.
    const context = (error as { context?: Response }).context;
    if (context && typeof context.json === "function") {
      try {
        const parsed = (await context.json()) as { error?: { code: string; message: string } };
        if (parsed?.error?.code) {
          throw new GatewayError(parsed.error.code, parsed.error.message, context.status);
        }
      } catch (inner) {
        if (inner instanceof GatewayError) throw inner;
      }
    }
    throw error;
  }

  if (data && typeof data === "object" && "error" in (data as Record<string, unknown>)) {
    const e = (data as { error: { code: string; message: string } }).error;
    throw new GatewayError(e.code, e.message, 0);
  }

  return data as T;
}

/** Registra um conector e emite uma credencial de ingestão (token exibido uma única vez). */
export async function registerConnector(
  input: ConnectorInput
): Promise<{ connector: Connector; issued: IssuedCredential }> {
  const res = await adminCall<RegisterConnectorResponse>("connectors.register", {
    name: input.name,
    siteId: input.siteId ?? null,
    unitName: input.unitName ?? null,
    version: input.version ?? null,
  });
  return { connector: res.connector, issued: { credential: res.credential, token: res.token } };
}

/** Emite uma nova credencial para um conector existente (rotação). */
export async function issueCredential(connectorId: string): Promise<IssuedCredential> {
  const res = await adminCall<IssueCredentialResponse>("credentials.issue", { connectorId });
  return { credential: res.credential, token: res.token };
}

/** Revoga uma credencial individual — efeito imediato no Gateway. */
export async function revokeCredential(credentialId: string): Promise<void> {
  await adminCall("credentials.revoke", { credentialId });
}

/** Revoga o conector e todas as credenciais ativas dele. */
export async function revokeConnector(connectorId: string): Promise<void> {
  await adminCall("connectors.revoke", { connectorId });
}