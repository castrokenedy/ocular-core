import { supabase } from "@/lib/supabase";
import { getCurrentOrgId, DEFAULT_ORG_ID } from "@/lib/org";
import { newInternalId, formatDatePtBr } from "@/lib/clinicalIds";
import type { TimelineEvent } from "@/types/clinical";

export async function listTimelineByPatient(
  patientId: string,
  limit = 100
): Promise<TimelineEvent[]> {
  const { data, error } = await supabase
    .from("timeline_events")
    .select("*")
    .eq("patient_id", patientId)
    .order("occurred_at", { ascending: false })
    .limit(limit);
  if (error) throw error;
  return (data ?? []) as TimelineEvent[];
}

export interface CreateTimelineInput {
  patientId: string;
  eventType: string;
  entityType?: string;
  entityId?: string;
  title: string;
  description?: string;
  eye?: string;
  physician?: string;
  occurredAt?: string;
  metadata?: Record<string, unknown>;
}

export async function createTimelineEvent(input: CreateTimelineInput): Promise<void> {
  const orgId = (await getCurrentOrgId()) ?? DEFAULT_ORG_ID;
  const occurred = input.occurredAt ?? new Date().toISOString();
  const d = new Date(occurred);
  const { error } = await supabase.from("timeline_events").insert({
    id: newInternalId("EV"),
    organization_id: orgId,
    patient_id: input.patientId,
    event_type: input.eventType,
    entity_type: input.entityType ?? null,
    entity_id: input.entityId ?? null,
    title: input.title,
    description: input.description ?? null,
    eye: input.eye ?? null,
    physician: input.physician ?? null,
    type: input.eventType,
    date: formatDatePtBr(occurred),
    year: Number.isNaN(d.getTime()) ? new Date().getFullYear() : d.getFullYear(),
    occurred_at: occurred,
    metadata: input.metadata ?? {},
  });
  if (error) throw error;
}