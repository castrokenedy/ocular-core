import { supabase } from "@/lib/supabase";
import { getCurrentOrgId, DEFAULT_ORG_ID } from "@/lib/org";
import { newInternalId } from "@/lib/clinicalIds";
import { createTimelineEvent } from "@/services/timeline.service";
import { logAudit } from "@/lib/audit";
import type { Patient, PatientInput } from "@/types/clinical";

export interface PatientListParams {
  search?: string;
  status?: string;
  page?: number;
  pageSize?: number;
}

export async function listPatients(params: PatientListParams = {}): Promise<{
  items: Patient[];
  count: number;
}> {
  const { search, status, page = 0, pageSize = 20 } = params;
  const from = page * pageSize;
  const to = from + pageSize - 1;

  let query = supabase
    .from("patients")
    .select("*", { count: "exact" })
    .order("name", { ascending: true })
    .range(from, to);

  const term = search?.trim();
  if (term) {
    query = query.or(
      `name.ilike.%${term}%,medical_record_number.ilike.%${term}%,id.ilike.%${term}%`
    );
  }
  if (status && status !== "Todas") {
    query = query.eq("status", status);
  }

  const { data, error, count } = await query;
  if (error) throw error;
  return { items: (data ?? []) as Patient[], count: count ?? 0 };
}

export async function getPatient(id: string): Promise<Patient | null> {
  const { data, error } = await supabase
    .from("patients")
    .select("*")
    .eq("id", id)
    .maybeSingle();
  if (error) throw error;
  return (data as Patient) ?? null;
}

export async function createPatient(input: PatientInput): Promise<Patient> {
  const orgId = (await getCurrentOrgId()) ?? DEFAULT_ORG_ID;
  const id = newInternalId("PT");
  const mrn = `OC-${String(Math.floor(100000 + Math.random() * 899999))}`;
  const { data, error } = await supabase
    .from("patients")
    .insert({
      id,
      organization_id: orgId,
      name: input.name.trim(),
      dob: input.dob || null,
      sex: input.sex || null,
      status: input.status || "Novo",
      email: input.email || null,
      phone: input.phone || null,
      notes: input.notes || null,
      medical_record_number: mrn,
      exam_count: 0,
      last_exam: null,
    })
    .select("*")
    .maybeSingle();
  if (error) throw error;

  await createTimelineEvent({
    patientId: id,
    eventType: "patient.created",
    entityType: "patient",
    entityId: id,
    title: "Paciente cadastrado",
    description: `${input.name.trim()} adicionado ao sistema.`,
  });
  await logAudit("patient.created", "patient", id, { mrn });

  return data as Patient;
}

export async function updatePatient(id: string, patch: Partial<Patient>): Promise<void> {
  const { error } = await supabase
    .from("patients")
    .update({ ...patch, updated_at: new Date().toISOString() })
    .eq("id", id);
  if (error) throw error;
  await logAudit("patient.updated", "patient", id, {});
}