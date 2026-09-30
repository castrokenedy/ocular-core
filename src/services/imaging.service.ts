import { supabase } from "@/lib/supabase";
import { getCurrentOrgId, DEFAULT_ORG_ID } from "@/lib/org";
import { createTimelineEvent } from "@/services/timeline.service";
import { logAudit } from "@/lib/audit";
import { signPaths, listImagesByExam, listImagesByPatient } from "@/services/images.service";
import { getExam } from "@/services/exams.service";
import type {
  ExamImaging,
  ImagingInstance,
  ImagingInstanceInput,
  ImagingSeries,
  ImagingSeriesInput,
  ImagingStatus,
  ImagingStudy,
  ImagingStudyInput,
  StudyWithSeries,
  ViewerImage,
} from "@/types/imaging";
import type { ExamImage } from "@/types/clinical";

export interface StudyListParams {
  status?: ImagingStatus | ImagingStatus[] | "all";
  patientId?: string;
  examId?: string;
  modality?: string;
  search?: string;
  page?: number;
  pageSize?: number;
}

export interface StudyListResult {
  items: ImagingStudy[];
  count: number;
}

// ─────────────────────────────────────────────────────────────
// Leituras
// ─────────────────────────────────────────────────────────────

async function attachStudyCounts(studies: ImagingStudy[]): Promise<ImagingStudy[]> {
  if (studies.length === 0) return studies;
  const ids = studies.map((s) => s.id);

  const [seriesRes, instancesRes] = await Promise.all([
    supabase.from("imaging_series").select("id, study_id").in("study_id", ids),
    supabase.from("imaging_instances").select("id, study_id").in("study_id", ids),
  ]);
  if (seriesRes.error) throw seriesRes.error;
  if (instancesRes.error) throw instancesRes.error;

  const seriesCount = new Map<string, number>();
  (seriesRes.data ?? []).forEach((s: { study_id: string }) =>
    seriesCount.set(s.study_id, (seriesCount.get(s.study_id) ?? 0) + 1)
  );
  const instanceCount = new Map<string, number>();
  (instancesRes.data ?? []).forEach((i: { study_id: string }) =>
    instanceCount.set(i.study_id, (instanceCount.get(i.study_id) ?? 0) + 1)
  );

  return studies.map((s) => ({
    ...s,
    series_count: seriesCount.get(s.id) ?? 0,
    instance_count: instanceCount.get(s.id) ?? 0,
  }));
}

export async function listStudies(params: StudyListParams = {}): Promise<StudyListResult> {
  const { status, patientId, examId, modality, search, page = 0, pageSize = 20 } = params;
  const from = page * pageSize;
  const to = from + pageSize - 1;

  let query = supabase
    .from("imaging_studies")
    .select("*", { count: "exact" })
    .order("received_at", { ascending: false })
    .range(from, to);

  if (status && status !== "all") {
    query = Array.isArray(status) ? query.in("status", status) : query.eq("status", status);
  }
  if (patientId) query = query.eq("patient_id", patientId);
  if (examId) query = query.eq("exam_id", examId);
  if (modality && modality !== "Todas") query = query.eq("modality", modality);
  const term = search?.trim();
  if (term) {
    query = query.or(
      `patient_name_raw.ilike.%${term}%,patient_id_raw.ilike.%${term}%,accession_number.ilike.%${term}%,study_instance_uid.ilike.%${term}%`
    );
  }

  const { data, error, count } = await query;
  if (error) throw error;
  const items = await attachStudyCounts((data ?? []) as ImagingStudy[]);
  return { items, count: count ?? 0 };
}

export async function listUnmatchedStudies(): Promise<ImagingStudy[]> {
  const { data, error } = await supabase
    .from("imaging_studies")
    .select("*")
    .in("status", ["unmatched", "matching"])
    .order("received_at", { ascending: false });
  if (error) throw error;
  return attachStudyCounts((data ?? []) as ImagingStudy[]);
}

export async function getStudy(id: string): Promise<ImagingStudy | null> {
  const { data, error } = await supabase
    .from("imaging_studies")
    .select("*")
    .eq("id", id)
    .maybeSingle();
  if (error) throw error;
  return (data as ImagingStudy) ?? null;
}

export async function listStudiesByPatient(patientId: string): Promise<ImagingStudy[]> {
  const { data, error } = await supabase
    .from("imaging_studies")
    .select("*")
    .eq("patient_id", patientId)
    .neq("status", "archived")
    .order("received_at", { ascending: false });
  if (error) throw error;
  return attachStudyCounts((data ?? []) as ImagingStudy[]);
}

export async function listStudiesByExam(examId: string): Promise<ImagingStudy[]> {
  const { data, error } = await supabase
    .from("imaging_studies")
    .select("*")
    .eq("exam_id", examId)
    .neq("status", "archived")
    .order("received_at", { ascending: false });
  if (error) throw error;
  return attachStudyCounts((data ?? []) as ImagingStudy[]);
}

export async function listSeries(studyId: string): Promise<ImagingSeries[]> {
  const { data, error } = await supabase
    .from("imaging_series")
    .select("*")
    .eq("study_id", studyId)
    .order("series_number", { ascending: true, nullsFirst: false })
    .order("created_at", { ascending: true });
  if (error) throw error;
  return (data ?? []) as ImagingSeries[];
}

export async function getSeries(id: string): Promise<ImagingSeries | null> {
  const { data, error } = await supabase
    .from("imaging_series")
    .select("*")
    .eq("id", id)
    .maybeSingle();
  if (error) throw error;
  return (data as ImagingSeries) ?? null;
}

export async function listInstances(seriesId: string): Promise<ImagingInstance[]> {
  const { data, error } = await supabase
    .from("imaging_instances")
    .select("*")
    .eq("series_id", seriesId)
    .order("instance_number", { ascending: true, nullsFirst: false })
    .order("created_at", { ascending: true });
  if (error) throw error;
  const rows = (data ?? []) as ImagingInstance[];
  return withSignedInstanceUrls(rows);
}

export async function getInstance(id: string): Promise<ImagingInstance | null> {
  const { data, error } = await supabase
    .from("imaging_instances")
    .select("*")
    .eq("id", id)
    .maybeSingle();
  if (error) throw error;
  if (!data) return null;
  const [signed] = await withSignedInstanceUrls([data as ImagingInstance]);
  return signed ?? null;
}

async function withSignedInstanceUrls(rows: ImagingInstance[]): Promise<ImagingInstance[]> {
  if (rows.length === 0) return rows;
  const map = await signPaths(rows.map((r) => r.storage_path));
  return rows.map((r) => ({ ...r, url: map[r.storage_path] ?? null }));
}

// ─────────────────────────────────────────────────────────────
// Escritas / ingestão
// ─────────────────────────────────────────────────────────────

export interface CreateStudyResult {
  study: ImagingStudy;
  duplicate: boolean;
}

/**
 * Cria um estudo. Se já existir um estudo com o mesmo StudyInstanceUID dentro
 * da organização, NÃO cria duplicado — retorna o existente (duplicate = true).
 */
export async function createStudy(input: ImagingStudyInput): Promise<CreateStudyResult> {
  const orgId = (await getCurrentOrgId()) ?? DEFAULT_ORG_ID;

  if (input.studyInstanceUid) {
    const { data: existing, error: findErr } = await supabase
      .from("imaging_studies")
      .select("*")
      .eq("organization_id", orgId)
      .eq("study_instance_uid", input.studyInstanceUid)
      .maybeSingle();
    if (findErr) throw findErr;
    if (existing) return { study: existing as ImagingStudy, duplicate: true };
  }

  const { data, error } = await supabase
    .from("imaging_studies")
    .insert({
      organization_id: orgId,
      patient_id: input.patientId ?? null,
      exam_id: input.examId ?? null,
      device_id: input.deviceId ?? null,
      study_instance_uid: input.studyInstanceUid ?? null,
      accession_number: input.accessionNumber ?? null,
      study_date: input.studyDate ?? null,
      study_time: input.studyTime ?? null,
      study_description: input.studyDescription ?? null,
      modality: input.modality ?? null,
      source: input.source ?? "upload",
      status: input.status ?? "received",
      patient_name_raw: input.patientNameRaw ?? null,
      patient_id_raw: input.patientIdRaw ?? null,
      patient_birth_date_raw: input.patientBirthDateRaw ?? null,
      patient_sex_raw: input.patientSexRaw ?? null,
      metadata: input.metadata ?? null,
    })
    .select("*")
    .maybeSingle();
  if (error) throw error;

  const study = data as ImagingStudy;
  await logAudit("imaging.study.received", "imaging_study", study.id, {
    modality: study.modality,
    source: study.source,
  });
  return { study, duplicate: false };
}

export async function createSeries(input: ImagingSeriesInput): Promise<ImagingSeries> {
  const orgId = (await getCurrentOrgId()) ?? DEFAULT_ORG_ID;
  const { data, error } = await supabase
    .from("imaging_series")
    .insert({
      organization_id: orgId,
      study_id: input.studyId,
      series_instance_uid: input.seriesInstanceUid ?? null,
      series_number: input.seriesNumber ?? null,
      series_description: input.seriesDescription ?? null,
      modality: input.modality ?? null,
      body_part: input.bodyPart ?? null,
      laterality: input.laterality ?? null,
      metadata: input.metadata ?? null,
    })
    .select("*")
    .maybeSingle();
  if (error) throw error;
  return data as ImagingSeries;
}

export async function createInstance(input: ImagingInstanceInput): Promise<ImagingInstance> {
  const orgId = (await getCurrentOrgId()) ?? DEFAULT_ORG_ID;

  if (input.sopInstanceUid) {
    const { data: existing } = await supabase
      .from("imaging_instances")
      .select("*")
      .eq("organization_id", orgId)
      .eq("sop_instance_uid", input.sopInstanceUid)
      .maybeSingle();
    if (existing) return existing as ImagingInstance;
  }

  const { data, error } = await supabase
    .from("imaging_instances")
    .insert({
      organization_id: orgId,
      study_id: input.studyId,
      series_id: input.seriesId,
      sop_instance_uid: input.sopInstanceUid ?? null,
      sop_class_uid: input.sopClassUid ?? null,
      instance_number: input.instanceNumber ?? null,
      storage_path: input.storagePath,
      original_filename: input.originalFilename ?? null,
      mime_type: input.mimeType ?? null,
      transfer_syntax_uid: input.transferSyntaxUid ?? null,
      rows: input.rows ?? null,
      columns: input.columns ?? null,
      photometric_interpretation: input.photometricInterpretation ?? null,
      bits_allocated: input.bitsAllocated ?? null,
      bits_stored: input.bitsStored ?? null,
      number_of_frames: input.numberOfFrames ?? null,
      metadata: input.metadata ?? null,
    })
    .select("*")
    .maybeSingle();
  if (error) throw error;

  await refreshSeriesCount(input.seriesId);
  await logAudit("imaging.instance.created", "imaging_instance", (data as ImagingInstance).id, {
    series_id: input.seriesId,
  });
  return data as ImagingInstance;
}

export async function refreshSeriesCount(seriesId: string): Promise<void> {
  const { count, error } = await supabase
    .from("imaging_instances")
    .select("id", { count: "exact", head: true })
    .eq("series_id", seriesId);
  if (error) throw error;
  await supabase
    .from("imaging_series")
    .update({ instance_count: count ?? 0, updated_at: new Date().toISOString() })
    .eq("id", seriesId);
}

export async function updateStudyStatus(studyId: string, status: ImagingStatus): Promise<void> {
  const { error } = await supabase
    .from("imaging_studies")
    .update({ status, updated_at: new Date().toISOString() })
    .eq("id", studyId);
  if (error) throw error;
}

// ─────────────────────────────────────────────────────────────
// Matching de paciente / exame / equipamento
// ─────────────────────────────────────────────────────────────

export async function matchStudyToPatient(
  studyId: string,
  patientId: string,
  confidence = 100
): Promise<void> {
  const orgId = (await getCurrentOrgId()) ?? DEFAULT_ORG_ID;
  const { error } = await supabase
    .from("imaging_studies")
    .update({
      patient_id: patientId,
      status: "matched",
      match_result: "MATCHED",
      match_confidence: confidence,
      updated_at: new Date().toISOString(),
    })
    .eq("id", studyId);
  if (error) throw error;

  await createTimelineEvent({
    patientId,
    eventType: "imaging.study.matched",
    entityType: "imaging_study",
    entityId: studyId,
    title: "Estudo de imagem vinculado",
    description: "Um estudo de imagem foi associado a este prontuário.",
    metadata: { study_id: studyId, organization_id: orgId },
  });
  await logAudit("imaging.study.matched", "imaging_study", studyId, { patient_id: patientId });
}

export async function linkStudyToExam(studyId: string, examId: string): Promise<void> {
  const { error } = await supabase
    .from("imaging_studies")
    .update({ exam_id: examId, updated_at: new Date().toISOString() })
    .eq("id", studyId);
  if (error) throw error;
}

export async function archiveStudy(studyId: string, reason?: string): Promise<void> {
  const { error } = await supabase
    .from("imaging_studies")
    .update({ status: "archived", updated_at: new Date().toISOString() })
    .eq("id", studyId);
  if (error) throw error;
  await logAudit("imaging.study.archived", "imaging_study", studyId, { reason: reason ?? null });
}

/**
 * Tenta identificar o equipamento de origem a partir dos metadados DICOM.
 * Não cria equipamentos duplicados automaticamente — apenas associa quando há
 * serial/station correspondente. Caso contrário, retorna null.
 */
export async function matchDeviceForStudy(study: ImagingStudy): Promise<string | null> {
  const meta = (study.metadata ?? {}) as Record<string, unknown>;
  const serial = typeof meta.deviceSerialNumber === "string" ? meta.deviceSerialNumber : null;
  const station = typeof meta.stationName === "string" ? meta.stationName : null;
  if (!serial && !station) return null;

  const { data, error } = await supabase
    .from("devices")
    .select("id, serial, station_name")
    .eq("organization_id", study.organization_id);
  if (error) throw error;

  const devices = (data ?? []) as Array<{ id: string; serial: string | null; station_name: string | null }>;
  const found = devices.find(
    (d) =>
      (serial && d.serial && d.serial.toLowerCase() === serial.toLowerCase()) ||
      (station && d.station_name && d.station_name.toLowerCase() === station.toLowerCase())
  );
  return found?.id ?? null;
}

// ─────────────────────────────────────────────────────────────
// Modelo unificado para o Viewer / Galerias
// ─────────────────────────────────────────────────────────────

function instanceToViewer(
  instance: ImagingInstance,
  study: ImagingStudy,
  series: ImagingSeries
): ViewerImage {
  const url = instance.url ?? null;
  return {
    id: instance.id,
    patientId: study.patient_id,
    examId: study.exam_id,
    studyId: study.id,
    seriesId: series.id,
    instanceId: instance.id,
    filename: instance.original_filename ?? "imagem",
    modality: series.modality ?? study.modality,
    eye: series.laterality,
    thumbnailUrl: url,
    previewUrl: url,
    originalUrl: url,
    seriesDescription: series.series_description,
    instanceNumber: instance.instance_number,
    numberOfFrames: instance.number_of_frames,
    createdAt: instance.created_at,
    origin: "imaging",
  };
}

function legacyToViewer(image: ExamImage): ViewerImage {
  const url = image.url ?? null;
  return {
    id: image.id,
    patientId: image.patient_id,
    examId: image.exam_id,
    studyId: null,
    seriesId: null,
    instanceId: null,
    filename: image.filename,
    modality: image.modality,
    eye: image.eye,
    thumbnailUrl: url,
    previewUrl: url,
    originalUrl: url,
    seriesDescription: null,
    instanceNumber: null,
    numberOfFrames: null,
    createdAt: image.created_at,
    origin: "legacy",
  };
}

async function buildStudiesWithSeries(studies: ImagingStudy[]): Promise<StudyWithSeries[]> {
  if (studies.length === 0) return [];
  const studyIds = studies.map((s) => s.id);

  const { data: seriesData, error: seriesErr } = await supabase
    .from("imaging_series")
    .select("*")
    .in("study_id", studyIds)
    .order("series_number", { ascending: true, nullsFirst: false })
    .order("created_at", { ascending: true });
  if (seriesErr) throw seriesErr;
  const series = (seriesData ?? []) as ImagingSeries[];
  const seriesIds = series.map((s) => s.id);

  let instances: ImagingInstance[] = [];
  if (seriesIds.length > 0) {
    const { data: instData, error: instErr } = await supabase
      .from("imaging_instances")
      .select("*")
      .in("series_id", seriesIds)
      .order("instance_number", { ascending: true, nullsFirst: false })
      .order("created_at", { ascending: true });
    if (instErr) throw instErr;
    instances = await withSignedInstanceUrls((instData ?? []) as ImagingInstance[]);
  }

  const instanceBySeries = new Map<string, ImagingInstance[]>();
  instances.forEach((inst) => {
    if (!instanceBySeries.has(inst.series_id)) instanceBySeries.set(inst.series_id, []);
    instanceBySeries.get(inst.series_id)!.push(inst);
  });

  const studyById = new Map(studies.map((s) => [s.id, s]));

  return studies.map((study) => {
    const studySeries = series.filter((s) => s.study_id === study.id);
    return {
      study: studyById.get(study.id) as ImagingStudy,
      series: studySeries.map((s) => ({
        series: s,
        instances: (instanceBySeries.get(s.id) ?? []).map((inst) => instanceToViewer(inst, study, s)),
      })),
    };
  });
}

/**
 * Carrega o modelo unificado de um exame: estudos estruturados (studies/series/
 * instances) + imagens legadas de `exam_images` que ainda não fazem parte de um
 * estudo (dedupe por storage_path).
 */
export async function loadExamImaging(examId: string): Promise<ExamImaging> {
  const [studies, legacyRows] = await Promise.all([
    listStudiesByExam(examId),
    listImagesByExam(examId),
  ]);
  const legacySigned = await signLegacy(legacyRows);
  const structured = await buildStudiesWithSeries(studies);

  const usedPaths = new Set<string>();
  const { data: pathsData } = await supabase
    .from("imaging_instances")
    .select("storage_path")
    .in(
      "study_id",
      studies.length > 0 ? studies.map((s) => s.id) : ["00000000-0000-0000-0000-000000000000"]
    );
  (pathsData ?? []).forEach((p: { storage_path: string }) => usedPaths.add(p.storage_path));

  const legacy = legacySigned
    .filter((img) => !usedPaths.has(img.storage_path))
    .map(legacyToViewer);

  return { studies: structured, legacy };
}

export async function loadPatientImaging(patientId: string): Promise<ExamImaging> {
  const [studies, legacyRows] = await Promise.all([
    listStudiesByPatient(patientId),
    listImagesByPatient(patientId),
  ]);
  const legacySigned = await signLegacy(legacyRows);
  const structured = await buildStudiesWithSeries(studies);
  const legacy = legacySigned.map(legacyToViewer);
  return { studies: structured, legacy };
}

async function signLegacy(rows: ExamImage[]): Promise<ExamImage[]> {
  if (rows.length === 0) return rows;
  const map = await signPaths(rows.map((r) => r.storage_path));
  return rows.map((r) => ({ ...r, url: map[r.storage_path] ?? null }));
}

/** Lista plana unificada (para galerias e contratos de integração). */
export async function getViewerImages(params: {
  examId?: string;
  patientId?: string;
}): Promise<ViewerImage[]> {
  const data = params.examId
    ? await loadExamImaging(params.examId)
    : params.patientId
    ? await loadPatientImaging(params.patientId)
    : { studies: [], legacy: [] };

  const structured = data.studies.flatMap((s) => s.series.flatMap((sr) => sr.instances));
  return [...structured, ...data.legacy];
}

// ─────────────────────────────────────────────────────────────
// Helper de teste (sem DICOM): cria um estudo a partir das imagens de um exame
// ─────────────────────────────────────────────────────────────

export async function createStudyFromExam(examId: string, patientId: string): Promise<ImagingStudy> {
  const [exam, examImages] = await Promise.all([getExam(examId), listImagesByExam(examId)]);
  if (!exam) throw new Error("Exame não encontrado.");
  if (examImages.length === 0) {
    throw new Error("Nenhuma imagem disponível neste exame para gerar o estudo.");
  }

  const { study, duplicate } = await createStudy({
    examId,
    patientId,
    modality: exam.modality ?? exam.type,
    studyDescription: `${exam.type} ${exam.eye ?? ""}`.trim(),
    studyDate: exam.performed_at ?? new Date().toISOString(),
    source: "upload",
    status: "ready",
    patientNameRaw: null,
    metadata: { created_from: "exam_images", exam_id: examId },
  });
  if (duplicate) return study;

  const series = await createSeries({
    studyId: study.id,
    seriesNumber: 1,
    seriesDescription: "Série 1",
    modality: exam.modality ?? exam.type,
    laterality: exam.eye ?? null,
  });

  let instanceNumber = 1;
  // Sequencial para preservar a ordem de upload.
  // eslint-disable-next-line no-restricted-syntax
  for (const img of examImages) {
    // eslint-disable-next-line no-await-in-loop
    await createInstance({
      studyId: study.id,
      seriesId: series.id,
      storagePath: img.storage_path,
      originalFilename: img.filename,
      mimeType: img.mime_type,
      instanceNumber,
      numberOfFrames: 1,
    });
    instanceNumber += 1;
  }

  await createTimelineEvent({
    patientId,
    eventType: "imaging.study.received",
    entityType: "imaging_study",
    entityId: study.id,
    title: "Estudo de imagem estruturado",
    description: `${exam.type} organizado em estudo com ${examImages.length} imagem(ns).`,
    metadata: { study_id: study.id, exam_id: examId },
  });

  return study;
}

export async function listStudySeriesAndInstances(
  studyId: string
): Promise<StudyWithSeries | null> {
  const study = await getStudy(studyId);
  if (!study) return null;
  const [built] = await buildStudiesWithSeries([study]);
  return built ?? null;
}