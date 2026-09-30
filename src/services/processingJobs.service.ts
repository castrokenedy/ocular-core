import { supabase } from "@/lib/supabase";
import { getCurrentOrgId, DEFAULT_ORG_ID } from "@/lib/org";
import { logAudit } from "@/lib/audit";
import { logEvent, EVENT_TYPES } from "@/lib/eventLog";
import type {
  CreateJobInput,
  ProcessingJob,
  ProcessingJobStatus,
} from "@/types/connector";

async function orgId(): Promise<string> {
  return (await getCurrentOrgId()) ?? DEFAULT_ORG_ID;
}

export async function listProcessingJobs(limit = 50): Promise<ProcessingJob[]> {
  const { data, error } = await supabase
    .from("processing_jobs")
    .select("*")
    .order("created_at", { ascending: false })
    .limit(limit);
  if (error) throw error;
  return (data ?? []) as ProcessingJob[];
}

/** Enfileira um job de processamento assíncrono. */
export async function createJob(input: CreateJobInput): Promise<ProcessingJob> {
  const organization_id = await orgId();
  const { data, error } = await supabase
    .from("processing_jobs")
    .insert({
      organization_id,
      type: input.type,
      entity_type: input.entityType ?? null,
      entity_id: input.entityId ?? null,
      status: "queued",
      priority: input.priority ?? 0,
      max_attempts: input.maxAttempts ?? 5,
      metadata: input.metadata ?? {},
    })
    .select("*")
    .maybeSingle();
  if (error) throw error;

  await logEvent({
    eventType: EVENT_TYPES.jobCreated,
    aggregateType: "processing_job",
    aggregateId: (data as ProcessingJob).id,
    payload: { type: input.type, entity_id: input.entityId ?? null },
  });
  await logAudit("processing.job.created", "processing_job", (data as ProcessingJob).id, {
    type: input.type,
  });
  return data as ProcessingJob;
}

export async function updateJobStatus(
  id: string,
  status: ProcessingJobStatus,
  opts: { error?: string | null } = {}
): Promise<void> {
  const now = new Date().toISOString();
  const patch: Record<string, unknown> = { status, updated_at: now };
  if (status === "running") patch.started_at = now;
  if (status === "succeeded" || status === "failed" || status === "cancelled") {
    patch.completed_at = now;
  }
  if ("error" in opts) patch.error = opts.error ?? null;

  const { error } = await supabase.from("processing_jobs").update(patch).eq("id", id);
  if (error) throw error;

  await logEvent({
    eventType: EVENT_TYPES.jobStatusChanged,
    aggregateType: "processing_job",
    aggregateId: id,
    payload: { status },
  });
  await logAudit("processing.job.status_changed", "processing_job", id, { status });
}

/** Reprocessa um job: incrementa tentativas e devolve para a fila. */
export async function retryJob(job: ProcessingJob): Promise<void> {
  const now = new Date().toISOString();
  const { error } = await supabase
    .from("processing_jobs")
    .update({
      status: "queued" as ProcessingJobStatus,
      attempts: (job.attempts ?? 0) + 1,
      error: null,
      completed_at: null,
      updated_at: now,
    })
    .eq("id", job.id);
  if (error) throw error;

  await logEvent({
    eventType: EVENT_TYPES.jobStatusChanged,
    aggregateType: "processing_job",
    aggregateId: job.id,
    payload: { status: "queued", retry: true, attempts: (job.attempts ?? 0) + 1 },
  });
}