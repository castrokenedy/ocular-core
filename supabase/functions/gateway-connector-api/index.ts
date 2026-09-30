// ============================================================================
// OCULAR GATEWAY — CONNECTOR API  (TEMPORARY GATEWAY ADAPTER — ACTIVE)
// ----------------------------------------------------------------------------
// This Edge Function is a TEMPORARY, functional Gateway/API adapter running on
// Readdy Backend. It is NOT the definitive Ocular Gateway. The official
// architecture is a standalone Python/FastAPI Gateway (external service) that
// will reproduce this exact HTTP contract (see GATEWAY_API_CONTRACT.md) so the
// frontend and connectors never need to change during migration.
//
// Machine-to-machine authority lives HERE (server-side):
//   - Connector Token authentication (Bearer)
//   - server-side resolution of connector_id + organization_id
//   - never trusts a client-supplied organization_id (cross-tenant rejected)
//   - heartbeat persistence
//   - idempotent ingestion session creation
//   - ingestion completion -> processing job (ACK fast, process async)
//
// The React frontend NEVER implements connector authentication.
// ============================================================================

import { createClient, type SupabaseClient } from "https://esm.sh/@supabase/supabase-js@2";

const SUPABASE_URL = Deno.env.get("SUPABASE_URL")!;
const SERVICE_ROLE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const ENVIRONMENT = Deno.env.get("OCULAR_ENV") ?? "production";
const SERVICE_NAME = "ocular-gateway";

const API_PREFIX = "/api/v1";

// ---------------------------------------------------------------------------
// Error model (stable contract — reproduced by the Python gateway)
// ---------------------------------------------------------------------------
type ErrorCode =
  | "CONNECTOR_UNAUTHORIZED"
  | "CONNECTOR_REVOKED"
  | "CONNECTOR_DISABLED"
  | "INVALID_REQUEST"
  | "IDEMPOTENCY_CONFLICT"
  | "SESSION_NOT_FOUND"
  | "DATABASE_UNAVAILABLE"
  | "INTERNAL_ERROR";

const ERROR_STATUS: Record<ErrorCode, number> = {
  CONNECTOR_UNAUTHORIZED: 401,
  CONNECTOR_REVOKED: 403,
  CONNECTOR_DISABLED: 403,
  INVALID_REQUEST: 400,
  IDEMPOTENCY_CONFLICT: 409,
  SESSION_NOT_FOUND: 404,
  DATABASE_UNAVAILABLE: 503,
  INTERNAL_ERROR: 500,
};

const ERROR_MESSAGE: Record<ErrorCode, string> = {
  CONNECTOR_UNAUTHORIZED: "Connector authentication failed.",
  CONNECTOR_REVOKED: "Connector credential has been revoked.",
  CONNECTOR_DISABLED: "Connector is disabled or no longer exists.",
  INVALID_REQUEST: "The request is invalid.",
  IDEMPOTENCY_CONFLICT: "Idempotency conflict for this connector.",
  SESSION_NOT_FOUND: "Ingestion session not found.",
  DATABASE_UNAVAILABLE: "The service is temporarily unavailable.",
  INTERNAL_ERROR: "Unexpected internal error.",
};

// ---------------------------------------------------------------------------
// Ingestion state machine (valid transitions only)
// ---------------------------------------------------------------------------
const INGESTION_TRANSITIONS: Record<string, string[]> = {
  created: ["receiving", "validating", "matching", "processing", "error", "expired"],
  receiving: ["validating", "matching", "processing", "error", "expired"],
  validating: ["matching", "processing", "error", "expired"],
  matching: ["processing", "unmatched", "error", "expired"],
  processing: ["ready", "completed", "unmatched", "error"],
  ready: ["completed", "error"],
  unmatched: ["processing", "completed", "error"],
  error: ["processing", "expired"],
  completed: [],
  expired: [],
};

function canTransition(from: string, to: string): boolean {
  return (INGESTION_TRANSITIONS[from] ?? []).includes(to);
}

// ---------------------------------------------------------------------------
// HTTP helpers
// ---------------------------------------------------------------------------
function corsHeaders(origin: string | null): Record<string, string> {
  return {
    // The connector API is machine-to-machine. Production should use an explicit
    // allowlist (Gateway config); we echo a present Origin to keep the admin
    // simulator working while never hardcoding "*" blindly.
    "Access-Control-Allow-Origin": origin ?? "*",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers":
      "authorization, content-type, idempotency-key, x-correlation-id, x-request-id, apikey, x-client-info",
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
  code: ErrorCode,
  requestId: string,
  correlationId: string,
  origin: string | null,
  message?: string,
  statusOverride?: number,
): Response {
  return json(
    {
      error: {
        code,
        message: message ?? ERROR_MESSAGE[code],
        requestId,
        correlationId,
      },
    },
    statusOverride ?? ERROR_STATUS[code],
    origin,
  );
}

// ---------------------------------------------------------------------------
// Structured logging — never logs secrets, tokens, images or clinical content
// ---------------------------------------------------------------------------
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

// ---------------------------------------------------------------------------
// Connector authentication (server-side authority)
// ---------------------------------------------------------------------------
interface AuthContext {
  credential: { id: string; organization_id: string; connector_id: string; scope: string | null };
  connector: { id: string; name: string; status: string | null };
  organizationId: string;
  connectorId: string;
}

async function authenticate(
  req: Request,
  admin: SupabaseClient,
): Promise<{ ok: true; ctx: AuthContext } | { ok: false; code: ErrorCode }> {
  const header = req.headers.get("authorization") ?? "";
  const match = header.match(/^Bearer\s+(.+)$/i);
  if (!match) return { ok: false, code: "CONNECTOR_UNAUTHORIZED" };
  const token = match[1].trim();
  if (!token) return { ok: false, code: "CONNECTOR_UNAUTHORIZED" };

  const tokenHash = await sha256Hex(token);
  const { data: cred, error } = await admin
    .from("connector_credentials")
    .select("id, organization_id, connector_id, scope, status, revoked_at")
    .eq("token_hash", tokenHash)
    .maybeSingle();
  if (error) return { ok: false, code: "DATABASE_UNAVAILABLE" };
  if (!cred) return { ok: false, code: "CONNECTOR_UNAUTHORIZED" };
  if (cred.status !== "active" || cred.revoked_at) return { ok: false, code: "CONNECTOR_REVOKED" };

  const { data: connector } = await admin
    .from("connectors")
    .select("id, name, status")
    .eq("id", cred.connector_id)
    .maybeSingle();
  if (!connector) return { ok: false, code: "CONNECTOR_DISABLED" };
  if (connector.status === "revoked") return { ok: false, code: "CONNECTOR_REVOKED" };

  // best-effort: track credential usage
  await admin
    .from("connector_credentials")
    .update({ last_used_at: new Date().toISOString() })
    .eq("id", cred.id);

  return {
    ok: true,
    ctx: {
      credential: {
        id: cred.id,
        organization_id: cred.organization_id,
        connector_id: cred.connector_id,
        scope: cred.scope,
      },
      connector: { id: connector.id, name: connector.name, status: connector.status },
      organizationId: cred.organization_id,
      connectorId: cred.connector_id,
    },
  };
}

/** Reject any client-supplied organization id that does not match the credential. */
function resolveOrgGuard(
  body: Record<string, unknown>,
  organizationId: string,
): { ok: true } | { ok: false } {
  const supplied = body.organizationId ?? body.organization_id;
  if (supplied != null && String(supplied) !== organizationId) return { ok: false };
  return { ok: true };
}

// ---------------------------------------------------------------------------
// Observability + audit helpers
// ---------------------------------------------------------------------------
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
    // observability must never block the ingestion flow
  }
}

async function logAudit(
  admin: SupabaseClient,
  input: {
    organizationId: string;
    action: string;
    entityType?: string | null;
    entityId?: string | null;
    metadata?: Record<string, unknown>;
  },
): Promise<void> {
  try {
    await admin.from("audit_logs").insert({
      organization_id: input.organizationId,
      user_id: null,
      action: input.action,
      entity_type: input.entityType ?? null,
      entity_id: input.entityId ?? null,
      metadata: input.metadata ?? {},
    });
  } catch {
    // audit must never block the ingestion flow
  }
}

// ---------------------------------------------------------------------------
// Route handlers
// ---------------------------------------------------------------------------
function handleMe(ctx: AuthContext, origin: string | null): Response {
  return json(
    {
      connectorId: ctx.connectorId,
      organizationId: ctx.organizationId,
      connectorName: ctx.connector.name,
      scope: ctx.credential.scope,
      status: "authenticated",
    },
    200,
    origin,
  );
}

async function handleHeartbeat(
  req: Request,
  admin: SupabaseClient,
  ctx: AuthContext,
  correlationId: string,
  origin: string | null,
): Promise<Response> {
  let body: Record<string, unknown> = {};
  try {
    body = (await req.json()) as Record<string, unknown>;
  } catch {
    body = {};
  }

  if (!resolveOrgGuard(body, ctx.organizationId).ok) {
    return errorResponse(
      "INVALID_REQUEST",
      "",
      correlationId,
      origin,
      "organizationId does not match the authenticated connector.",
      403,
    );
  }

  const now = new Date().toISOString();
  const patch: Record<string, unknown> = { last_seen_at: now, status: "online", updated_at: now };
  if (typeof body.version === "string" && body.version.trim()) {
    patch.version = body.version.trim().slice(0, 40);
  }
  if (typeof body.queueDepth === "number" && Number.isFinite(body.queueDepth)) {
    patch.queue_depth = Math.max(0, Math.trunc(body.queueDepth));
  }
  if (typeof body.diskUsagePercent === "number" && Number.isFinite(body.diskUsagePercent)) {
    patch.disk_usage = body.diskUsagePercent;
  }
  if (typeof body.devicesDetected === "number" && Number.isFinite(body.devicesDetected)) {
    patch.devices_detected = Math.max(0, Math.trunc(body.devicesDetected));
  }

  const { error } = await admin.from("connectors").update(patch).eq("id", ctx.connectorId);
  if (error) return errorResponse("DATABASE_UNAVAILABLE", "", correlationId, origin);

  await logEvent(admin, {
    organizationId: ctx.organizationId,
    eventType: "connector.heartbeat",
    aggregateType: "connector",
    aggregateId: ctx.connectorId,
    correlationId,
    payload: {
      queue_depth: patch.queue_depth ?? null,
      devices_detected: patch.devices_detected ?? null,
      version: patch.version ?? null,
    },
  });

  log("info", {
    event: "connector.heartbeat",
    correlation_id: correlationId,
    organization_id: ctx.organizationId,
    connector_id: ctx.connectorId,
  });

  // Effective status is derived server-side from last_seen_at. A freshly
  // received heartbeat is "online"; staleness downgrades it on read.
  return json(
    { accepted: true, serverTime: now, connectorId: ctx.connectorId, status: "online" },
    200,
    origin,
  );
}

async function handleCreateSession(
  req: Request,
  admin: SupabaseClient,
  ctx: AuthContext,
  correlationId: string,
  origin: string | null,
): Promise<Response> {
  const idempotencyKey = (req.headers.get("idempotency-key") ?? "").trim();
  if (!idempotencyKey) {
    return errorResponse(
      "INVALID_REQUEST",
      "",
      correlationId,
      origin,
      "Missing required Idempotency-Key header.",
    );
  }

  let body: Record<string, unknown> = {};
  try {
    body = (await req.json()) as Record<string, unknown>;
  } catch {
    body = {};
  }

  if (!resolveOrgGuard(body, ctx.organizationId).ok) {
    return errorResponse(
      "INVALID_REQUEST",
      "",
      correlationId,
      origin,
      "organizationId does not match the authenticated connector.",
      403,
    );
  }

  const orgId = ctx.organizationId;

  // Idempotency: same organization + idempotency key returns the SAME operation.
  const { data: existing, error: existingError } = await admin
    .from("ingestion_sessions")
    .select("*")
    .eq("organization_id", orgId)
    .eq("idempotency_key", idempotencyKey)
    .maybeSingle();
  if (existingError) return errorResponse("DATABASE_UNAVAILABLE", "", correlationId, origin);
  if (existing) {
    await logEvent(admin, {
      organizationId: orgId,
      eventType: "ingestion.session.duplicate",
      aggregateType: "ingestion_session",
      aggregateId: existing.id,
      correlationId,
      payload: { idempotency_key: idempotencyKey },
    });
    return json({ session: existing, duplicated: true }, 200, origin);
  }

  const studyUid =
    typeof body.studyInstanceUID === "string"
      ? body.studyInstanceUID.trim()
      : typeof body.studyInstanceUid === "string"
        ? body.studyInstanceUid.trim()
        : null;
  const expected =
    typeof body.expectedInstances === "number" && Number.isFinite(body.expectedInstances)
      ? Math.max(0, Math.trunc(body.expectedInstances))
      : null;
  const source = typeof body.source === "string" ? body.source : "dicom";
  const metadata =
    body.metadata && typeof body.metadata === "object"
      ? (body.metadata as Record<string, unknown>)
      : {};

  const now = new Date().toISOString();
  const { data, error } = await admin
    .from("ingestion_sessions")
    .insert({
      organization_id: orgId,
      connector_id: ctx.connectorId,
      device_id: null,
      status: "created",
      idempotency_key: idempotencyKey,
      study_instance_uid: studyUid,
      expected_instances: expected,
      received_instances: 0,
      started_at: now,
      last_activity_at: now,
      metadata: { source, ...metadata },
    })
    .select("*")
    .maybeSingle();

  if (error) {
    // Unique race: constraint ingestion_sessions_idem_uniq (organization_id, idempotency_key)
    if ((error as { code?: string }).code === "23505") {
      const { data: again } = await admin
        .from("ingestion_sessions")
        .select("*")
        .eq("organization_id", orgId)
        .eq("idempotency_key", idempotencyKey)
        .maybeSingle();
      if (again) {
        await logEvent(admin, {
          organizationId: orgId,
          eventType: "ingestion.session.duplicate",
          aggregateType: "ingestion_session",
          aggregateId: again.id,
          correlationId,
          payload: { idempotency_key: idempotencyKey },
        });
        return json({ session: again, duplicated: true }, 200, origin);
      }
      return errorResponse("IDEMPOTENCY_CONFLICT", "", correlationId, origin);
    }
    return errorResponse("DATABASE_UNAVAILABLE", "", correlationId, origin);
  }

  await logEvent(admin, {
    organizationId: orgId,
    eventType: "ingestion.session.created",
    aggregateType: "ingestion_session",
    aggregateId: data.id,
    correlationId,
    payload: { idempotency_key: idempotencyKey, study_instance_uid: studyUid },
  });
  await logAudit(admin, {
    organizationId: orgId,
    action: "ingestion.session.created",
    entityType: "ingestion_session",
    entityId: data.id,
    metadata: { connector_id: ctx.connectorId },
  });

  log("info", {
    event: "ingestion.session.created",
    correlation_id: correlationId,
    organization_id: orgId,
    connector_id: ctx.connectorId,
  });

  return json({ session: data, duplicated: false }, 201, origin);
}

async function handleGetSession(
  admin: SupabaseClient,
  ctx: AuthContext,
  sessionId: string,
  correlationId: string,
  origin: string | null,
): Promise<Response> {
  const { data, error } = await admin
    .from("ingestion_sessions")
    .select("*")
    .eq("id", sessionId)
    .eq("organization_id", ctx.organizationId)
    .maybeSingle();
  if (error) return errorResponse("DATABASE_UNAVAILABLE", "", correlationId, origin);
  if (!data) return errorResponse("SESSION_NOT_FOUND", "", correlationId, origin);
  return json({ session: data }, 200, origin);
}

async function handleCompleteSession(
  req: Request,
  admin: SupabaseClient,
  ctx: AuthContext,
  sessionId: string,
  correlationId: string,
  origin: string | null,
): Promise<Response> {
  const { data: session, error } = await admin
    .from("ingestion_sessions")
    .select("*")
    .eq("id", sessionId)
    .eq("organization_id", ctx.organizationId)
    .maybeSingle();
  if (error) return errorResponse("DATABASE_UNAVAILABLE", "", correlationId, origin);
  if (!session) return errorResponse("SESSION_NOT_FOUND", "", correlationId, origin);

  if (!canTransition(session.status, "processing")) {
    return errorResponse(
      "INVALID_REQUEST",
      "",
      correlationId,
      origin,
      `Invalid state transition: '${session.status}' -> 'processing'.`,
      409,
    );
  }

  const now = new Date().toISOString();
  const { error: updateError } = await admin
    .from("ingestion_sessions")
    .update({ status: "processing", last_activity_at: now, updated_at: now })
    .eq("id", session.id);
  if (updateError) return errorResponse("DATABASE_UNAVAILABLE", "", correlationId, origin);

  // ACK fast — create the async job and return. No heavy work in the request.
  const { data: job, error: jobError } = await admin
    .from("processing_jobs")
    .insert({
      organization_id: ctx.organizationId,
      type: "dicom_validation",
      entity_type: "ingestion_session",
      entity_id: session.id,
      status: "queued",
      attempts: 0,
      max_attempts: 5,
      priority: 0,
      metadata: {
        connector_id: ctx.connectorId,
        study_instance_uid: session.study_instance_uid,
        correlation_id: correlationId,
      },
    })
    .select("*")
    .maybeSingle();
  if (jobError) {
    log("warn", {
      event: "ingestion.complete.job_create_failed",
      correlation_id: correlationId,
      error: String(jobError.message ?? jobError),
    });
  }

  await logEvent(admin, {
    organizationId: ctx.organizationId,
    eventType: "ingestion.session.status_changed",
    aggregateType: "ingestion_session",
    aggregateId: session.id,
    correlationId,
    payload: { status: "processing" },
  });
  if (job) {
    await logEvent(admin, {
      organizationId: ctx.organizationId,
      eventType: "processing.job.created",
      aggregateType: "processing_job",
      aggregateId: job.id,
      correlationId,
      payload: { type: "dicom_validation", entity_id: session.id },
    });
  }
  await logAudit(admin, {
    organizationId: ctx.organizationId,
    action: "ingestion.session.completed",
    entityType: "ingestion_session",
    entityId: session.id,
    metadata: { connector_id: ctx.connectorId, processing_job_id: job?.id ?? null },
  });

  log("info", {
    event: "ingestion.session.completed",
    correlation_id: correlationId,
    organization_id: ctx.organizationId,
    connector_id: ctx.connectorId,
    session_id: session.id,
  });

  return json(
    { accepted: true, sessionId: session.id, status: "processing", processingJobId: job?.id ?? null },
    202,
    origin,
  );
}

// ---------------------------------------------------------------------------
// Entry point
// ---------------------------------------------------------------------------
Deno.serve(async (req: Request): Promise<Response> => {
  const origin = req.headers.get("origin");

  if (req.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: corsHeaders(origin) });
  }

  const requestId = req.headers.get("x-request-id") ?? crypto.randomUUID();
  const correlationId = req.headers.get("x-correlation-id") ?? requestId;
  const url = new URL(req.url);
  const path = url.pathname.toLowerCase();

  const admin = createClient(SUPABASE_URL, SERVICE_ROLE_KEY, {
    auth: { persistSession: false, autoRefreshToken: false },
  });

  try {
    // ---- Health checks (no authentication) --------------------------------
    if (path.endsWith("/health/live")) {
      return json({ status: "ok" }, 200, origin);
    }
    if (path.endsWith("/health/ready")) {
      let database = "ok";
      try {
        const { error } = await admin.from("organizations").select("id").limit(1);
        if (error) database = "unavailable";
      } catch {
        database = "unavailable";
      }
      const ready = database === "ok";
      return json(
        { status: ready ? "ready" : "not_ready", checks: { database } },
        ready ? 200 : 503,
        origin,
      );
    }

    // ---- Everything below requires connector authentication ---------------
    const auth = await authenticate(req, admin);
    if (!auth.ok) {
      log("warn", {
        event: "connector.auth.failed",
        code: auth.code,
        request_id: requestId,
        correlation_id: correlationId,
      });
      return errorResponse(auth.code, requestId, correlationId, origin);
    }
    const ctx = auth.ctx;

    const apiIndex = path.indexOf(API_PREFIX);
    const route = apiIndex >= 0 ? path.slice(apiIndex + API_PREFIX.length) : path;
    const segments = route.split("/").filter(Boolean);

    // /connectors/me
    if (segments[0] === "connectors" && segments[1] === "me" && req.method === "GET") {
      return handleMe(ctx, origin);
    }
    // /connectors/heartbeat
    if (segments[0] === "connectors" && segments[1] === "heartbeat" && req.method === "POST") {
      return await handleHeartbeat(req, admin, ctx, correlationId, origin);
    }
    // /ingestion/sessions
    if (segments[0] === "ingestion" && segments[1] === "sessions") {
      if (segments.length === 2 && req.method === "POST") {
        return await handleCreateSession(req, admin, ctx, correlationId, origin);
      }
      if (segments.length === 3 && req.method === "GET") {
        return await handleGetSession(admin, ctx, segments[2], correlationId, origin);
      }
      if (segments.length === 4 && segments[3] === "complete" && req.method === "POST") {
        return await handleCompleteSession(req, admin, ctx, segments[2], correlationId, origin);
      }
    }

    return errorResponse(
      "INVALID_REQUEST",
      requestId,
      correlationId,
      origin,
      `Unknown route: ${req.method} ${route}`,
    );
  } catch (err) {
    // Internal details are logged server-side, never returned to the caller.
    log("error", {
      event: "gateway.unhandled_error",
      request_id: requestId,
      correlation_id: correlationId,
      error: err instanceof Error ? err.message : String(err),
    });
    return errorResponse("INTERNAL_ERROR", requestId, correlationId, origin);
  }
});
