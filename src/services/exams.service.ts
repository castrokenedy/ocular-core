import { supabase } from "@/lib/supabase";
import { getCurrentOrgId, DEFAULT_ORG_ID } from "@/lib/org";
import { newExamId } from "@/lib/clinicalIds";
import { createTimelineEvent } from "@/services/timeline.service";
import { logAudit } from "@/lib/audit";
import type { Exam, ExamInput, ExamStatus } from "@/types/clinical";

export async function listExamsByPatient(patientId: string): Promise<Exam[]> {
  const { data, error } = await supabase
    .from("exams")
    .select("*")
    .eq("patient_id", patientId)
    .order("performed_at", { ascending: false, nullsFirst: false });
  if (error) throw error;
  return (data ?? []) as Exam[];
}

export async function listExamsByStatuses(statuses: ExamStatus[]): Promise<Exam[]> {
  const { data, error } = await supabase
    .from("exams")
    .select("*")
    .in("status", statuses)
    .order("performed_at", { ascending: false, nullsFirst: false })
    .limit(100);
  if (error) throw error;
  return (data ?? []) as Exam[];
}

export async function getExam(id: string): Promise<Exam | null> {
  const { data, error } = await supabase
    .from("exams")
    .select("*")
    .eq("id", id)
    .maybeSingle();
  if (error) throw error;
  return (data as Exam) ?? null;
}

function brDate(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleDateString("pt-BR");
}

export async function createExam(input: ExamInput, patientName?: string): Promise<Exam> {
  const orgId = (await getCurrentOrgId()) ?? DEFAULT_ORG_ID;
  const id = newExamId();
  const { data, error } = await supabase
    .from("exams")
    .insert({
      id,
      organization_id: orgId,
      patient_id: input.patientId,
      type: input.type,
      modality: input.modality,
      eye: input.eye,
      status: "received",
      date: brDate(input.performedAt),
      performed_at: input.performedAt,
      device: input.device ?? null,
      observations: input.observations ?? null,
      source: input.source ?? "manual",
      report_status: "draft",
      session_id: `SESS-${new Date(input.performedAt).toISOString().slice(0, 10).replace(/-/g, "")}`,
    })
    .select("*")
    .maybeSingle();
  if (error) throw error;

  await createTimelineEvent({
    patientId: input.patientId,
    eventType: "exam.created",
    entityType: "exam",
    entityId: id,
    title: `${input.type} — ${input.eye}`,
    description: patientName ? `Exame registrado para ${patientName}.` : "Exame registrado.",
    eye: input.eye === "NA" ? undefined : input.eye,
    occurredAt: input.performedAt,
  });
  await logAudit("exam.created", "exam", id, {
    type: input.type,
    modality: input.modality,
    eye: input.eye,
  });

  return data as Exam;
}

export async function updateExam(id: string, patch: Partial<Exam>): Promise<void> {
  const { error } = await supabase
    .from("exams")
    .update({ ...patch, updated_at: new Date().toISOString() })
    .eq("id", id);
  if (error) throw error;
}