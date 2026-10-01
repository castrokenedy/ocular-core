// ─────────────────────────────────────────────────────────────
// OCULAR VIEWER — MAPPERS (API DTO → domínio do frontend)
//
// §38 do sprint: manter o contrato de API separado do modelo de domínio.
// API DTO (viewerApi.ts) → mapper → domínio (imaging.ts).
// Nada é inferido: modalidade/lateralidade/status vêm só do backend.
// ─────────────────────────────────────────────────────────────

import { processingStatusToCellStatus } from "@/lib/imagingModalities";
import type {
  ApiDerivativeSummary,
  ApiDerivativeType,
  ApiDevice,
  ApiFrameManifest,
  ApiImagingMetadata,
  ApiInstanceDetail,
  ApiInstanceSummary,
  ApiLaterality,
  ApiSeriesSummary,
  ApiStudyDetail,
  ApiTimelineItem,
} from "@/types/viewerApi";
import type {
  ClinicalModality,
  FrameManifest,
  ImagingSeries,
  ImagingStatus,
  ImagingStudy,
  ImagingTimelineEntry,
  Laterality,
  ViewportImagingMetadata,
  ViewerImage,
} from "@/types/imaging";

// §7 — Lateralidade.
// A API usa OD/OS/OU/UNKNOWN. O domínio legado do frontend usa OD/OS/OU/NA
// ("não informada"). A conversão UNKNOWN → NA fica ISOLADA AQUI (boundary do mapper)
// e NÃO é espalhada pela aplicação. O valor cru da API (incl. UNKNOWN) é preservado
// nos campos `lateralities` da timeline/estudo. Nunca inferimos lateralidade.
// Dívida de domínio: unificar o sentinela (UNKNOWN) no domínio numa sprint futura.
export function mapApiLaterality(value: ApiLaterality | string | null | undefined): Laterality {
  const v = (value ?? "").trim().toUpperCase();
  if (v === "OD" || v === "OS" || v === "OU") return v;
  return "NA";
}

// §9 — Modalidade clínica. UNKNOWN permanece UNKNOWN (nunca reclassificamos).
export function mapApiModality(
  value: string | null | undefined
): ClinicalModality {
  const v = (value ?? "").trim().toUpperCase();
  switch (v) {
    case "OCT":
    case "FUNDUS":
    case "VISUAL_FIELD":
    case "TOPOGRAPHY":
    case "TOMOGRAPHY":
    case "ANGIOGRAPHY":
    case "BIOMETRY":
    case "DOCUMENT":
      return v;
    default:
      return "UNKNOWN";
  }
}

export function deviceLabel(devices: ApiDevice[] | null | undefined): string | null {
  if (!devices || devices.length === 0) return null;
  const parts = devices
    .map((d) => [d.manufacturer, d.model].filter(Boolean).join(" ").trim())
    .filter((s) => s.length > 0);
  if (parts.length === 0) return null;
  return Array.from(new Set(parts)).join(" / ");
}

/** Combina study_date + study_time (HHMMSS) em ISO. */
export function buildOccurredAt(
  date: string | null | undefined,
  time: string | null | undefined
): string | null {
  if (!date) return null;
  const [y, m, d] = date.split("-").map(Number);
  if (!y || !m || !d) return null;
  let hh = 0;
  let mm = 0;
  let ss = 0;
  if (time && /^\d{6}$/.test(time)) {
    hh = Number(time.slice(0, 2));
    mm = Number(time.slice(2, 4));
    ss = Number(time.slice(4, 6));
  }
  const dt = new Date(y, m - 1, d, hh, mm, ss);
  if (Number.isNaN(dt.getTime())) return null;
  return dt.toISOString();
}

/** §3 — status agregado do processamento → vocabulário do Imaging Core. */
export function studyStatusFromProcessing(status: string | null | undefined): ImagingStatus {
  switch (status) {
    case "PROCESSING":
    case "RECEIVED":
    case "STORED":
      return "processing";
    case "READY":
    case "WARNING":
      return "ready";
    case "FAILED":
      return "error";
    case "UNSUPPORTED":
      return "archived";
    default:
      return "received";
  }
}

// §4 — Timeline (uma célula = estudo × modalidade clínica)
export function mapTimelineItemToEntry(
  item: ApiTimelineItem,
  _patientId: string
): ImagingTimelineEntry | null {
  const occurredAt = buildOccurredAt(item.study_date, item.study_time);
  if (!item.study_date || !occurredAt) return null;

  return {
    id: `${item.study_id}:${item.clinical_modality}`,
    date: item.study_date,
    occurredAt,
    modality: mapApiModality(item.clinical_modality),
    laterality: mapApiLaterality(item.laterality),
    status: processingStatusToCellStatus(item.processing_status),
    deviceId: null,
    studyIds: [item.study_id],
    examIds: [],
    studyInstanceUid: item.study_instance_uid,
    studyTime: item.study_time,
    studyDescription: item.study_description,
    dicomModalities: item.dicom_modalities,
    lateralities: item.lateralities,
    devices: item.devices,
    seriesIds: item.series_ids,
    seriesCount: item.series_count,
    instanceCount: item.instance_count,
    thumbnailDerivativeId: item.thumbnail_derivative_id,
    hasThumbnail: item.has_thumbnail,
    processingStatus: item.processing_status,
    source: "python",
  };
}

export function mapTimelineItemToStudy(item: ApiTimelineItem, patientId: string): ImagingStudy {
  const occurredAt = buildOccurredAt(item.study_date, item.study_time) ?? item.study_date ?? "";
  return {
    id: item.study_id,
    organization_id: "",
    patient_id: patientId,
    exam_id: null,
    device_id: null,
    study_instance_uid: item.study_instance_uid,
    accession_number: null,
    study_date: item.study_date,
    study_time: item.study_time,
    study_description: item.study_description,
    modality: item.clinical_modality,
    source: "dicom",
    status: studyStatusFromProcessing(item.processing_status),
    match_result: null,
    match_confidence: null,
    patient_name_raw: null,
    patient_id_raw: null,
    patient_birth_date_raw: null,
    patient_sex_raw: null,
    metadata: null,
    received_at: occurredAt,
    created_at: occurredAt,
    updated_at: null,
    series_count: item.series_count,
    instance_count: item.instance_count,
    processing_status: item.processing_status,
    clinical_modalities: [item.clinical_modality],
    devices: item.devices,
    source_api: "python",
    laterality: mapApiLaterality(item.laterality),
  };
}

/** §4 — StudyDetail (enriquece o estudo carregado da timeline). */
export function mapStudyDetailToStudy(detail: ApiStudyDetail): Partial<ImagingStudy> {
  return {
    id: detail.id,
    patient_id: detail.patient_id,
    exam_id: detail.exam_id,
    study_instance_uid: detail.study_instance_uid,
    study_date: detail.study_date,
    study_time: detail.study_time,
    study_description: detail.study_description,
    modality: detail.clinical_modalities?.[0] ?? detail.dicom_modality ?? null,
    status: (detail.status as ImagingStatus) ?? "received",
    match_result: detail.match_result,
    series_count: detail.series_count,
    instance_count: detail.instance_count,
    processing_status: detail.processing_status,
    clinical_modalities: detail.clinical_modalities ?? [],
    received_at: detail.received_at ?? "",
    updated_at: detail.updated_at,
  };
}

// §4 — Series
export function mapApiSeriesSummary(s: ApiSeriesSummary): ImagingSeries {
  return {
    id: s.id,
    organization_id: "",
    study_id: s.study_id,
    series_instance_uid: s.series_instance_uid,
    series_number: s.series_number,
    series_description: s.series_description,
    modality: s.clinical_modality,
    body_part: null,
    laterality: s.laterality === "UNKNOWN" ? null : s.laterality,
    instance_count: s.instance_count,
    metadata: {
      dicom_modality: s.dicom_modality,
      clinical_modality: s.clinical_modality,
      processing_status: s.processing_status,
      device: s.device,
      thumbnail_derivative_id: s.thumbnail_derivative_id,
    },
    created_at: "",
    updated_at: null,
  };
}

// §4 — Instances (ViewerImage = modelo unificado consumido pelo Viewer)
export function mapApiInstanceSummary(i: ApiInstanceSummary, seriesDescription?: string | null): ViewerImage {
  return {
    id: i.id,
    patientId: null,
    examId: null,
    studyId: i.study_id,
    seriesId: i.series_id,
    instanceId: i.id,
    filename: i.sop_instance_uid ?? `Instância ${i.instance_number ?? "—"}`,
    modality: null,
    eye: mapApiLaterality(i.laterality),
    thumbnailUrl: null,
    previewUrl: null,
    originalUrl: null, // NUNCA o DICOM original
    seriesDescription: seriesDescription ?? null,
    instanceNumber: i.instance_number,
    numberOfFrames: i.number_of_frames,
    createdAt: "",
    origin: "imaging",
    sopInstanceUid: i.sop_instance_uid,
    thumbnailDerivativeId: i.thumbnail_derivative_id,
    previewDerivativeId: i.preview_derivative_id,
    processingStatus: i.processing_status,
    classification: i.classification,
  };
}

export function mapFrameManifest(m: ApiFrameManifest | null): FrameManifest | null {
  if (!m) return null;
  return {
    frameCount: m.frame_count,
    representativeFrameIndex: m.representative_frame_index,
    strategy: m.strategy,
    strategyNote: m.strategy_note,
  };
}

export function mapImagingMetadata(
  m: ApiImagingMetadata | null
): ViewportImagingMetadata | null {
  if (!m) return null;
  return {
    manufacturer: m.manufacturer,
    model: m.model,
    deviceSerialNumber: m.device_serial_number,
    stationName: m.station_name,
  };
}

export function mapApiInstanceDetail(i: ApiInstanceDetail): ViewerImage {
  const base = mapApiInstanceSummary(i);
  return {
    ...base,
    frameManifest: mapFrameManifest(i.frame_manifest),
    imagingMetadata: mapImagingMetadata(i.imaging_metadata),
  };
}

// §4 — Derivatives: usar sempre as de `is_current: true`.
export function pickCurrentDerivative(
  derivatives: ApiDerivativeSummary[] | null | undefined,
  type: ApiDerivativeType
): ApiDerivativeSummary | null {
  if (!derivatives || derivatives.length === 0) return null;
  const current = derivatives.filter(
    (d) => d.is_current && d.derivative_type === type
  );
  if (current.length === 0) return null;
  // mais recente primeiro
  return current.sort((a, b) => (a.created_at < b.created_at ? 1 : -1))[0];
}