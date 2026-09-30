// ============================================================================
// OCULAR GATEWAY — ADMIN API  (TEMPORARY GATEWAY ADAPTER — ACTIVE)
// ----------------------------------------------------------------------------
// Server-side administrative surface used by the React admin UI. It performs the
// operations that must NOT live in the browser:
//   - connector registration + credential issuance (token generated + hashed
//     server-side; the plaintext token is returned ONCE and never stored)
//   - credential / connector revocation (immediate effect)
//
// Authentication: the caller presents the user's JWT (verify_jwt = true). The
// organization is resolved SERVER-SIDE from org_members — a client-supplied
// organization id is never trusted.
//
// The React frontend only ADMINISTRATES (register / list / revoke / view).
// It never authenticates a connector (machine-to-machine) — that belongs to
// gateway-connector-api and, in the target architecture, to the Python Gateway.
// ============================================================================

import { createClient, type SupabaseClient } from "https://esm.sh/@supabase/supabase-js@2";

const SUPABASE_URL = Deno.env.get("SUPABASE_URL")!;
const SERVICE_ROLE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const ANON_KEY = Deno.env.get("SUPABASE_ANON_KEY")!;
const ENVIRONMENT = Deno.env.get("OCULAR_ENV") ?? "production";
const SERVICE_NAME = "ocular-gateway-admin";

// Organização padrão do tenant (fallback idêntico ao frontend, mantido aqui para
// quando o usuário ainda não possui membership explícita).
const DEFAULT_ORG_ID = "00000000-0000-0000-0000-000000000001";

const ERROR_STATUS: Record<string, number> = {
  UNAUTHENTICATED: 401,
  FORBIDDEN: 403,
  INVALID_REQUEST: 400,
  NOT_FOUND: 404,
  DATABASE_UNAVAILABLE: 503,
  INTERNAL_ERROR: 500,
};

const ERROR_MESSAGE: Record<string, string> = {
  UNAUTHENTICATED: "Authentication required.",
  FORBIDDEN: "You are not allowed to perform this operation.",
  INVALID_REQUEST: "The request is invalid.",
  NOT_FOUND: "Resource not found.",
  DATABASE_UNAVAILABLE: "The service is temporarily unavailable.",
  INTERNAL_ERROR: "Unexpected internal error.",
};

// ---------------------------------------------------------------------------
// HTTP + logging helpers
// ---------------------------------------------------------------------------
function corsHeaders(origin: string | null): Record<string, string> {
  return {
    "Access-Control-Allow-Origin": origin ?? "*",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers":
      "authorization, content-type, x-correlation-id, x-request-id, apikey, x-client-info",
    Vary: "Origin",
  };
}

function json(body: unknown, status: number, origin: string | null): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...corsHeaders(origin) },
  });
}

function errorResponse(
  code: string,
  requestId: string,
  correlationId: string,
  origin: string | null,
  message?: string,
  statusOverride?: number,
): Response {
  return json(
    { error: { code, message: message ?? ERROR_MESSAGE[code] ?? "Error", requestId, correlationId } },
    statusOverride ?? ERROR_STATUS[code] ?? 500,
    origin,
  );
}

function log(level: "info" | "warn" | "error", fields: Record<string, unknown>): void {
  console.log(
    JSON.stringify({
      timestamp: new Date().toISOString(),
      level,
      service: SERVICE_NAME,
      environment: ENVIRONMENT,
      ...fields,
    }),
  );
}

async function sha256Hex(text: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

// Connector tokens require cryptographic entropy and are stored ONLY as a hash.
// Format: oc_live_<random> — the plaintext is shown once at issuance/rotation.
function generateConnectorToken(): string {
  const bytes = new Uint8Array(32);
  crypto.getRandomValues(bytes);
  const body = Array.from(bytes)
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
  return `oc_live_${body}`;
}

// ---------------------------------------------------------------------------
// Auth + org resolution (server-side authority)
// ---------------------------------------------------------------------------
async function resolveUser(
  req: Request,
  authClient: SupabaseClient,
): Promise<{ id: string } | null> {
  const header = req.headers.get("authorization") ?? "";
  const token = header.replace(/^Bearer\s+/i, "").trim();
  if (!token) return null;
  try {
    const { data, error } = await authClient.auth.getUser(token);
    if (error || !data?.user) return null;
    return { id: data.user.id };
  } catch {
    return null;
  }
}

async function resolveOrg(admin: SupabaseClient, userId: string): Promise<string> {
  try {
    const { data } = await admin
      .from("org_members")
      .select("organization_id")
      .eq("user_id", userId)
      .order("created_at", { ascending: true })
      .limit(1)
      .maybeSingle();
    if (data?.organization_id) return data.organization_id as string;
  } catch {
    // fall through to default
  }
  return DEFAULT_ORG_ID;
}

async function logAudit(
  admin: SupabaseClient,
  input: {
    organizationId: string;
    userId: string | null;
    action: string;
    entityType?: string | null;
    entityId?: string | null;
    metadata?: Record<string, unknown>;
  },
): Promise<void> {
  try {
    await admin.from("audit_logs").insert({
      organization_id: input.organizationId,
      user_id: input.userId,
      action: input.action,
      entity_type: input.entityType ?? null,
      entity_id: input.entityId ?? null,
      metadata: input.metadata ?? {},
    });
  } catch {
    // audit must never block the operation
  }
}

async function logEvent(
  admin: SupabaseClient,
  input: {
    organizationId: string;
    eventType: string;
    aggregateType?: string | null;
    aggregateId?: string | null;
    payload?: Record<string, unknown>;
    correlationId?: string | null;
  },
): Promise<void> {
  try {
    await admin.from("event_log").insert({
      organization_id: input.organizationId,
      event_type: input.eventType,
      event_version: 1,
      aggregate_type: input.aggregateType ?? null,
      aggregate_id: input.aggregateId ?? null,
      correlation_id: input.correlationId ?? null,
      payload: input.payload ?? {},
      occurred_at: new Date().toISOString(),
    });
  } catch {
    // observability must never block the operation
  }
}

// ---------------------------------------------------------------------------
// Operations
// ---------------------------------------------------------------------------
interface OpContext {
  admin: SupabaseClient;
  organizationId: string;
  userId: string;
  correlationId: string;
  origin: string | null;
}

async function opConnectorsRegister(ctx: OpContext, body: Record<string, unknown>): Promise<Response> {
  const name = typeof body.name === "string" ? body.name.trim() : "";
  if (!name) return errorResponse("INVALID_REQUEST", "", ctx.correlationId, ctx.origin, "Connector name is required.");

  const siteId = typeof body.siteId === "string" && body.siteId.trim() ? body.siteId.trim() : null;
  const unitName =
    typeof body.unitName === "string" && body.unitName.trim() ? body.unitName.trim() : null;
  const version =
    typeof body.version === "string" && body.version.trim() ? body.version.trim() : "1.0.0";

  const { data: connector, error } = await ctx.admin
    .from("connectors")
    .insert({
      organization_id: ctx.organizationId,
      name,
      site_id: siteId,
      unit_name: unitName,
      version,
      status: "registered",
      metadata: {},
    })
    .select("*")
    .maybeSingle();
  if (error || !connector) {
    return errorResponse("DATABASE_UNAVAILABLE", "", ctx.correlationId, ctx.origin);
  }

  const token = generateConnectorToken();
  const tokenHash = await sha256Hex(token);
  const { data: credential, error: credError } = await ctx.admin
    .from("connector_credentials")
    .insert({
      organization_id: ctx.organizationId,
      connector_id: connector.id,
      token_prefix: token.slice(0, 14),
      token_hash: tokenHash,
      scope: "ingest",
      status: "active",
      metadata: {},
    })
    .select("id, organization_id, connector_id, token_prefix, scope, status, created_at, last_used_at, revoked_at")
    .maybeSingle();
  if (credError || !credential) {
    // avoid orphan connector
    await ctx.admin.from("connectors").delete().eq("id", connector.id);
    return errorResponse("DATABASE_UNAVAILABLE", "", ctx.correlationId, ctx.origin);
  }

  await logEvent(ctx.admin, {
    organizationId: ctx.organizationId,
    eventType: "connector.registered",
    aggregateType: "connector",
    aggregateId: connector.id,
    correlationId: ctx.correlationId,
    payload: { name },
  });
  await logAudit(ctx.admin, {
    organizationId: ctx.organizationId,
    userId: ctx.userId,
    action: "connector.registered",
    entityType: "connector",
    entityId: connector.id,
    metadata: { name },
  });

  log("info", { event: "connector.registered", organization_id: ctx.organizationId, connector_id: connector.id });

  // The plaintext token is returned exactly once and never persisted.
  return json({ connector, credential, token }, 201, ctx.origin);
}

async function opCredentialsIssue(ctx: OpContext, body: Record<string, unknown>): Promise<Response> {
  const connectorId = typeof body.connectorId === "string" ? body.connectorId : "";
  if (!connectorId) return errorResponse("INVALID_REQUEST", "", ctx.correlationId, ctx.origin, "connectorId is required.");

  const { data: connector } = await ctx.admin
    .from("connectors")
    .select("id")
    .eq("id", connectorId)
    .eq("organization_id", ctx.organizationId)
    .maybeSingle();
  if (!connector) return errorResponse("NOT_FOUND", "", ctx.correlationId, ctx.origin, "Connector not found.");

  const token = generateConnectorToken();
  const tokenHash = await sha256Hex(token);
  const { data: credential, error } = await ctx.admin
    .from("connector_credentials")
    .insert({
      organization_id: ctx.organizationId,
      connector_id: connectorId,
      token_prefix: token.slice(0, 14),
      token_hash: tokenHash,
      scope: "ingest",
      status: "active",
      metadata: {},
    })
    .select("id, organization_id, connector_id, token_prefix, scope, status, created_at, last_used_at, revoked_at")
    .maybeSingle();
  if (error || !credential) return errorResponse("DATABASE_UNAVAILABLE", "", ctx.correlationId, ctx.origin);

  await logAudit(ctx.admin, {
    organizationId: ctx.organizationId,
    userId: ctx.userId,
    action: "connector.credential.issued",
    entityType: "connector_credential",
    entityId: credential.id,
    metadata: { connector_id: connectorId },
  });

  return json({ credential, token }, 201, ctx.origin);
}

async function opCredentialsRevoke(ctx: OpContext, body: Record<string, unknown>): Promise<Response> {
  const credentialId = typeof body.credentialId === "string" ? body.credentialId : "";
  if (!credentialId) return errorResponse("INVALID_REQUEST", "", ctx.correlationId, ctx.origin, "credentialId is required.");

  const now = new Date().toISOString();
  const { data: credential, error } = await ctx.admin
    .from("connector_credentials")
    .update({ status: "revoked", revoked_at: now })
    .eq("id", credentialId)
    .eq("organization_id", ctx.organizationId)
    .select("id, connector_id")
    .maybeSingle();
  if (error) return errorResponse("DATABASE_UNAVAILABLE", "", ctx.correlationId, ctx.origin);
  if (!credential) return errorResponse("NOT_FOUND", "", ctx.correlationId, ctx.origin, "Credential not found.");

  await logEvent(ctx.admin, {
    organizationId: ctx.organizationId,
    eventType: "connector.credential.revoked",
    aggregateType: "connector_credential",
    aggregateId: credentialId,
    correlationId: ctx.correlationId,
    payload: { connector_id: credential.connector_id },
  });
  await logAudit(ctx.admin, {
    organizationId: ctx.organizationId,
    userId: ctx.userId,
    action: "connector.credential.revoked",
    entityType: "connector_credential",
    entityId: credentialId,
    metadata: { connector_id: credential.connector_id },
  });

  return json({ revoked: true, credentialId }, 200, ctx.origin);
}

async function opConnectorsRevoke(ctx: OpContext, body: Record<string, unknown>): Promise<Response> {
  const connectorId = typeof body.connectorId === "string" ? body.connectorId : "";
  if (!connectorId) return errorResponse("INVALID_REQUEST", "", ctx.correlationId, ctx.origin, "connectorId is required.");

  const { data: connector } = await ctx.admin
    .from("connectors")
    .select("id")
    .eq("id", connectorId)
    .eq("organization_id", ctx.organizationId)
    .maybeSingle();
  if (!connector) return errorResponse("NOT_FOUND", "", ctx.correlationId, ctx.origin, "Connector not found.");

  const now = new Date().toISOString();
  // Revoke every active credential, then the connector itself — immediate effect.
  await ctx.admin
    .from("connector_credentials")
    .update({ status: "revoked", revoked_at: now })
    .eq("connector_id", connectorId)
    .eq("status", "active");
  const { error } = await ctx.admin
    .from("connectors")
    .update({ status: "revoked", updated_at: now })
    .eq("id", connectorId);
  if (error) return errorResponse("DATABASE_UNAVAILABLE", "", ctx.correlationId, ctx.origin);

  await logEvent(ctx.admin, {
    organizationId: ctx.organizationId,
    eventType: "connector.revoked",
    aggregateType: "connector",
    aggregateId: connectorId,
    correlationId: ctx.correlationId,
  });
  await logAudit(ctx.admin, {
    organizationId: ctx.organizationId,
    userId: ctx.userId,
    action: "connector.revoked",
    entityType: "connector",
    entityId: connectorId,
    metadata: {},
  });

  return json({ revoked: true, connectorId }, 200, ctx.origin);
}

// ---------------------------------------------------------------------------
// Entry point
// ---------------------------------------------------------------------------
Deno.serve(async (req: Request): Promise<Response> => {
  const origin = req.headers.get("origin");

  if (req.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: corsHeaders(origin) });
  }
  if (req.method !== "POST") {
    return errorResponse("INVALID_REQUEST", "", "", origin, "Use POST.", 405);
  }

  const requestId = req.headers.get("x-request-id") ?? crypto.randomUUID();
  const correlationId = req.headers.get("x-correlation-id") ?? requestId;

  // Two separate clients: anon client ONLY for auth.getUser(token); the
  // service-role client ONLY for privileged database work. Never call
  // auth.getUser on the service-role client.
  const authClient = createClient(SUPABASE_URL, ANON_KEY, {
    auth: { persistSession: false, autoRefreshToken: false },
  });
  const admin = createClient(SUPABASE_URL, SERVICE_ROLE_KEY, {
    auth: { persistSession: false, autoRefreshToken: false },
  });

  try {
    const user = await resolveUser(req, authClient);
    if (!user) {
      log("warn", { event: "admin.auth.failed", request_id: requestId, correlation_id: correlationId });
      return errorResponse("UNAUTHENTICATED", requestId, correlationId, origin);
    }
    const organizationId = await resolveOrg(admin, user.id);

    let body: Record<string, unknown> = {};
    try {
      body = (await req.json()) as Record<string, unknown>;
    } catch {
      body = {};
    }
    const op = typeof body.op === "string" ? body.op : "";

    const ctx: OpContext = { admin, organizationId, userId: user.id, correlationId, origin };

    switch (op) {
      case "connectors.register":
        return await opConnectorsRegister(ctx, body);
      case "connectors.revoke":
        return await opConnectorsRevoke(ctx, body);
      case "credentials.issue":
        return await opCredentialsIssue(ctx, body);
      case "credentials.revoke":
        return await opCredentialsRevoke(ctx, body);
      default:
        return errorResponse("INVALID_REQUEST", requestId, correlationId, origin, `Unknown operation: '${op}'.`);
    }
  } catch (err) {
    log("error", {
      event: "gateway_admin.unhandled_error",
      request_id: requestId,
      correlation_id: correlationId,
      error: err instanceof Error ? err.message : String(err),
    });
    return errorResponse("INTERNAL_ERROR", requestId, correlationId, origin);
  }
});
