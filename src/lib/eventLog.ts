import { supabase } from "@/lib/supabase";
import { getCurrentOrgId, DEFAULT_ORG_ID } from "@/lib/org";

// Catálogo centralizado de tipos de evento (arquitetura orientada a eventos).
// MAKE OPERATIONS IDEMPOTENT · PROCESS ASYNCHRONOUSLY · ISOLATE FAILURES.
export const EVENT_TYPES = {
  connectorRegistered: "connector.registered",
  connectorHeartbeat: "connector.heartbeat",
  connectorRevoked: "connector.revoked",
  credentialRevoked: "connector.credential.revoked",
  credentialRejected: "connector.credential.rejected",
  ingestionCreated: "ingestion.session.created",
  ingestionDuplicate: "ingestion.session.duplicate",
  ingestionStatusChanged: "ingestion.session.status_changed",
  jobCreated: "processing.job.created",
  jobStatusChanged: "processing.job.status_changed",
} as const;

export type EventType = (typeof EVENT_TYPES)[keyof typeof EVENT_TYPES];

export interface LogEventInput {
  eventType: string;
  aggregateType?: string | null;
  aggregateId?: string | null;
  payload?: Record<string, unknown>;
  correlationId?: string | null;
  causationId?: string | null;
}

/**
 * Publica um evento no event_log (append-only). Observabilidade nunca deve
 * bloquear o fluxo principal — falhas aqui são silenciosas.
 */
export async function logEvent(input: LogEventInput): Promise<void> {
  try {
    const organization_id = (await getCurrentOrgId()) ?? DEFAULT_ORG_ID;
    await supabase.from("event_log").insert({
      organization_id,
      event_type: input.eventType,
      event_version: 1,
      aggregate_type: input.aggregateType ?? null,
      aggregate_id: input.aggregateId ?? null,
      correlation_id: input.correlationId ?? null,
      causation_id: input.causationId ?? null,
      payload: input.payload ?? {},
      occurred_at: new Date().toISOString(),
    });
  } catch {
    // não bloqueia o fluxo clínico
  }
}