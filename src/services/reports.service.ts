import { supabase } from "@/lib/supabase";
import { getCurrentOrgId, DEFAULT_ORG_ID } from "@/lib/org";
import { newReportId } from "@/lib/clinicalIds";
import { createTimelineEvent } from "@/services/timeline.service";
import { logAudit } from "@/lib/audit";
import type { Report, ReportStatus } from "@/types/clinical";

export interface ReportListParams {
  status?: string;
  patientId?: string;
  search?: string;
  page?: number;
  pageSize?: number;
}

export async function listReports(params: ReportListParams = {}): Promise<{
  items: Report[];
  count: number;
}> {
  const { status, patientId, search, page = 0, pageSize = 20 } = params;
  const from = page * pageSize;
  const to = from + pageSize - 1;

  let query = supabase
    .from("reports")
    .select("*", { count: "exact" })
    .order("created_at", { ascending: false })
    .range(from, to);

  if (status && status !== "Todos") query = query.eq("status", status);
  if (patientId) query = query.eq("patient_id", patientId);
  const term = search?.trim();
  if (term) query = query.or(`patient.ilike.%${term}%,exam.ilike.%${term}%,id.ilike.%${term}%`);

  const { data, error, count } = await query;
  if (error) throw error;
  return { items: (data ?? []) as Report[], count: count ?? 0 };
}

export async function getReport(id: string): Promise<Report | null> {
  const { data, error } = await supabase
    .from("reports")
    .select("*")
    .eq("id", id)
    .maybeSingle();
  if (error) throw error;
  return (data as Report) ?? null;
}

/** Cria (ou reaproveita) um rascunho de laudo associado a um exame. */
export async function createReportForExam(
  examId: string,
  patientId: string,
  physicianName?: string
): Promise<Report> {
  // Evita múltiplos rascunhos acidentais para o mesmo exame.
  const { data: existing } = await supabase
    .from("reports")
    .select("*")
    .eq("exam_id", examId)
    .in("status", ["draft", "review"])
    .order("created_at", { ascending: false })
    .limit(1)
    .maybeSingle();
  if (existing) return existing as Report;

  const { data: exam } = await supabase
    .from("exams")
    .select("type, modality, patient_id, date")
    .eq("id", examId)
    .maybeSingle();
  const { data: patient } = await supabase
    .from("patients")
    .select("name")
    .eq("id", patientId)
    .maybeSingle();

  const orgId = (await getCurrentOrgId()) ?? DEFAULT_ORG_ID;
  const id = newReportId();

  const { data, error } = await supabase
    .from("reports")
    .insert({
      id,
      organization_id: orgId,
      patient: (patient?.name as string) ?? null,
      patient_id: patientId,
      exam: (exam?.type as string) ?? null,
      exam_id: examId,
      type: `Laudo de ${(exam?.type as string) ?? "exame"}`,
      physician: physicianName ?? null,
      partner_doctor: "Não Aplicado",
      status: "draft",
      findings: "",
      impression: "",
      conduct: "",
      exam_date: (exam?.date as string) ?? null,
    })
    .select("*")
    .maybeSingle();
  if (error) throw error;

  await createTimelineEvent({
    patientId,
    eventType: "report.created",
    entityType: "report",
    entityId: id,
    title: "Laudo criado",
    description: `Rascunho de laudo iniciado para ${(exam?.type as string) ?? "exame"}.`,
  });
  await logAudit("report.created", "report", id, { exam_id: examId });

  return data as Report;
}

export async function updateReport(id: string, patch: Partial<Report>): Promise<void> {
  const { error } = await supabase
    .from("reports")
    .update({ ...patch, updated_at: new Date().toISOString() })
    .eq("id", id);
  if (error) throw error;
  await logAudit("report.updated", "report", id, {});
}

export async function signReport(
  id: string,
  physicianId: string | null,
  physicianName: string | null
): Promise<void> {
  const now = new Date().toISOString();
  const { data: report, error } = await supabase
    .from("reports")
    .update({
      status: "signed" as ReportStatus,
      signed_at: now,
      physician_id: physicianId,
      physician: physicianName ?? undefined,
      updated_at: now,
    })
    .eq("id", id)
    .select("*")
    .maybeSingle();
  if (error) throw error;

  if (report?.exam_id) {
    await supabase
      .from("exams")
      .update({ report_status: "signed", status: "signed", updated_at: now })
      .eq("id", report.exam_id);
  }
  if (report?.patient_id) {
    await createTimelineEvent({
      patientId: report.patient_id,
      eventType: "report.signed",
      entityType: "report",
      entityId: id,
      title: "Laudo assinado",
      description: `${report.type ?? "Laudo"} finalizado por ${physicianName ?? "médico responsável"}.`,
      physician: physicianName ?? undefined,
      occurredAt: now,
    });
  }
  await logAudit("report.signed", "report", id, { exam_id: report?.exam_id ?? null });
}