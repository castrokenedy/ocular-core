import { supabase } from "@/lib/supabase";
import {
  CLINICAL_MODALITY_ORDER,
  examStatusToCellStatus,
  normalizeModality,
  parseLaterality,
  studyStatusToCellStatus,
} from "@/lib/imagingModalities";
import { listStudiesByPatient } from "@/services/imaging.service";
import { listExamsByPatient } from "@/services/exams.service";
import type { Exam } from "@/types/clinical";
import type {
  ClinicalModality,
  ImagingStudy,
  ImagingTimeline,
  ImagingTimelineEntry,
} from "@/types/imaging";

/**
 * Camada de leitura da timeline longitudinal de imagem.
 * A UI NÃO fala direto com o banco — consome este service.
 * A normalização de modalidade é conservadora: sem certeza -> null
 * (a UI mostra "não informada" em vez de inventar).
 */

function toDateKey(iso: string | null | undefined): string | null {
  if (!iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

/** Carrega a lateralidade real por estudo (a partir das séries). Nunca inferida. */
async function loadLateralityByStudy(studyIds: string[]): Promise<Map<string, string>> {
  const map = new Map<string, string>();
  if (studyIds.length === 0) return map;
  const { data, error } = await supabase
    .from("imaging_series")
    .select("study_id, laterality")
    .in("study_id", studyIds);
  if (error) throw error;
  (data ?? []).forEach((row: { study_id: string; laterality: string | null }) => {
    if (row.laterality && !map.has(row.study_id)) map.set(row.study_id, row.laterality);
  });
  return map;
}

function studyEntry(
  study: ImagingStudy,
  lateralityByStudy: Map<string, string>,
  examById: Map<string, Exam>
): ImagingTimelineEntry | null {
  const occurredAt = study.study_date ?? study.received_at;
  const date = toDateKey(occurredAt);
  if (!date || !occurredAt) return null;

  const exam = study.exam_id ? examById.get(study.exam_id) : undefined;
  const modality =
    normalizeModality(study.modality) ?? normalizeModality(study.study_description);
  const laterality = parseLaterality(lateralityByStudy.get(study.id) ?? exam?.eye ?? null);

  return {
    id: `study:${study.id}`,
    date,
    occurredAt: new Date(occurredAt).toISOString(),
    modality,
    laterality,
    status: studyStatusToCellStatus(study.status),
    deviceId: study.device_id,
    studyIds: [study.id],
    examIds: study.exam_id ? [study.exam_id] : [],
  };
}

function examEntry(exam: Exam): ImagingTimelineEntry | null {
  const occurredAt = exam.performed_at ?? exam.created_at ?? null;
  const date = toDateKey(occurredAt);
  if (!date || !occurredAt) return null;

  const modality = normalizeModality(exam.modality) ?? normalizeModality(exam.type);
  return {
    id: `exam:${exam.id}`,
    date,
    occurredAt: new Date(occurredAt).toISOString(),
    modality,
    laterality: parseLaterality(exam.eye),
    status: examStatusToCellStatus(exam.status),
    deviceId: exam.device_id ?? null,
    studyIds: [],
    examIds: [exam.id],
  };
}

export async function listPatientImagingTimeline(patientId: string): Promise<ImagingTimeline> {
  const [studies, exams] = await Promise.all([
    listStudiesByPatient(patientId),
    listExamsByPatient(patientId),
  ]);

  const lateralityByStudy = await loadLateralityByStudy(studies.map((s) => s.id));
  const examById = new Map(exams.map((e) => [e.id, e]));

  const examIdsWithStudies = new Set(
    studies.map((s) => s.exam_id).filter((id): id is string => Boolean(id))
  );

  const entries: ImagingTimelineEntry[] = [];
  studies.forEach((s) => {
    const entry = studyEntry(s, lateralityByStudy, examById);
    if (entry) entries.push(entry);
  });
  // Exames que ainda não possuem estudo estruturado também aparecem na timeline.
  exams.forEach((e) => {
    if (examIdsWithStudies.has(e.id)) return;
    const entry = examEntry(e);
    if (entry) entries.push(entry);
  });

  entries.sort((a, b) => (a.occurredAt < b.occurredAt ? 1 : -1));

  const modalitiesSet = new Set<ClinicalModality>();
  entries.forEach((e) => {
    if (e.modality) modalitiesSet.add(e.modality);
  });
  const modalities = CLINICAL_MODALITY_ORDER.filter((m) => modalitiesSet.has(m));
  const dates = Array.from(new Set(entries.map((e) => e.date))).sort((a, b) => (a < b ? 1 : -1));

  return { entries, modalities, dates };
}