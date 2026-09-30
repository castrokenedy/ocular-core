import { supabase } from "@/lib/supabase";
import type { Patient } from "@/types/clinical";
import type { ImagingStudy, PatientMatchResult } from "@/types/imaging";

/**
 * Patient Matching Engine — V1.
 * NUNCA associa automaticamente em situação ambígua. Faz apenas correspondência
 * por prioridade e devolve um resultado que o humano confirma quando necessário.
 *
 * Prioridade:
 *   1. Prontuário (medical_record_number) / identificador exato
 *   2. identificador externo conhecido
 *   3. nome normalizado + data de nascimento
 *   4. nome + nascimento + sexo
 */

export function normalizeName(value: string | null | undefined): string {
  if (!value) return "";
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toUpperCase()
    .replace(/[^A-Z\s]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function digitsOnly(value: string | null | undefined): string {
  return (value ?? "").replace(/\D/g, "");
}

function birthMatches(a: string | null | undefined, b: string | null | undefined): boolean {
  const da = digitsOnly(a);
  const db = digitsOnly(b);
  return da.length >= 8 && db.length >= 8 && da.slice(0, 8) === db.slice(0, 8);
}

/** Remove sufixos de candidato usados por fontes externas (ex.: "-CAND"). */
function cleanExternalId(value: string | null | undefined): string {
  return (value ?? "").replace(/-CAND$/i, "").trim();
}

export interface CandidateMatch extends PatientMatchResult {
  patient: Patient;
}

function evaluate(study: ImagingStudy, patient: Patient): PatientMatchResult {
  const reasons: string[] = [];
  const externalId = cleanExternalId(study.patient_id_raw);
  const nameMatch =
    normalizeName(study.patient_name_raw) !== "" &&
    normalizeName(study.patient_name_raw) === normalizeName(patient.name);
  const dobMatch = birthMatches(study.patient_birth_date_raw, patient.dob);
  const sexMatch =
    !!study.patient_sex_raw &&
    !!patient.sex &&
    study.patient_sex_raw.toUpperCase().startsWith(patient.sex.toUpperCase());

  // Prioridade 1: prontuário exato
  if (patient.medical_record_number && externalId && patient.medical_record_number === externalId) {
    reasons.push("Prontuário idêntico");
    if (dobMatch || nameMatch) reasons.push("Dados demográficos consistentes");
    return {
      outcome: "MATCHED",
      confidence: dobMatch || nameMatch ? 100 : 95,
      patientId: patient.id,
      patientName: patient.name,
      medicalRecordNumber: patient.medical_record_number,
      reasons,
    };
  }

  // Prioridade 2: identificador interno conhecido
  if (externalId && patient.id === externalId) {
    reasons.push("Identificador interno do paciente idêntico");
    return {
      outcome: "MATCHED",
      confidence: 95,
      patientId: patient.id,
      patientName: patient.name,
      medicalRecordNumber: patient.medical_record_number ?? null,
      reasons,
    };
  }

  // Prioridade 3: nome + nascimento
  if (nameMatch && dobMatch) {
    reasons.push("Nome e data de nascimento correspondem");
    return {
      outcome: "MATCHED",
      confidence: sexMatch ? 92 : 85,
      patientId: patient.id,
      patientName: patient.name,
      medicalRecordNumber: patient.medical_record_number ?? null,
      reasons,
    };
  }

  // Prioridade 4: nome + nascimento + sexo (parcial)
  if (nameMatch && sexMatch) {
    reasons.push("Nome e sexo correspondem, nascimento divergente");
    return {
      outcome: "POSSIBLE_MATCH",
      confidence: 78,
      patientId: patient.id,
      patientName: patient.name,
      medicalRecordNumber: patient.medical_record_number ?? null,
      reasons,
    };
  }

  if (dobMatch || nameMatch) {
    reasons.push(nameMatch ? "Apenas o nome correspondente" : "Apenas a data de nascimento correspondente");
    return {
      outcome: "POSSIBLE_MATCH",
      confidence: dobMatch ? 72 : 65,
      patientId: patient.id,
      patientName: patient.name,
      medicalRecordNumber: patient.medical_record_number ?? null,
      reasons,
    };
  }

  return {
    outcome: "UNMATCHED",
    confidence: 0,
    patientId: null,
    patientName: null,
    reasons: [],
  };
}

/**
 * Calcula a melhor correspondência do estudo contra a lista de pacientes da
 * organização. Ambiguidade (mesma pontuação alta para >1 paciente) vira CONFLICT
 * e exige decisão humana.
 */
export async function matchStudyToPatients(study: ImagingStudy): Promise<PatientMatchResult> {
  const { data, error } = await supabase
    .from("patients")
    .select("*")
    .eq("organization_id", study.organization_id);
  if (error) throw error;

  const patients = (data ?? []) as Patient[];
  const scored = patients
    .map((p) => evaluate(study, p))
    .filter((r) => r.outcome !== "UNMATCHED")
    .sort((a, b) => b.confidence - a.confidence);

  if (scored.length === 0) {
    return {
      outcome: "UNMATCHED",
      confidence: 0,
      patientId: null,
      patientName: null,
      reasons: ["Nenhum paciente compatível encontrado"],
    };
  }

  const top = scored[0];
  const second = scored[1];
  // Empate forte entre dois pacientes = conflito (não associar automaticamente).
  if (second && second.outcome === "MATCHED" && second.confidence === top.confidence) {
    return {
      outcome: "CONFLICT",
      confidence: top.confidence,
      patientId: null,
      patientName: null,
      reasons: ["Mais de um paciente com a mesma pontuação — revisão manual necessária"],
    };
  }

  return top;
}

/** Lista candidatos para exibição humana (nome, prontuário, nascimento). */
export async function listPatientCandidates(study: ImagingStudy, limit = 5): Promise<CandidateMatch[]> {
  const { data, error } = await supabase
    .from("patients")
    .select("*")
    .eq("organization_id", study.organization_id);
  if (error) throw error;

  return ((data ?? []) as Patient[])
    .map((p) => ({ ...evaluate(study, p), patient: p }))
    .filter((r) => r.outcome !== "UNMATCHED")
    .sort((a, b) => b.confidence - a.confidence)
    .slice(0, limit);
}

export function matchOutcomeLabel(outcome: PatientMatchResult["outcome"]): string {
  switch (outcome) {
    case "MATCHED":
      return "Correspondência confirmada";
    case "POSSIBLE_MATCH":
      return "Possível correspondência";
    case "CONFLICT":
      return "Conflito — revisão manual";
    default:
      return "Sem correspondência";
  }
}