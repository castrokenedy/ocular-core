// ─────────────────────────────────────────────────────────────
// OCULAR VIEWER API — DTOs (contrato v1, Sprint 04E-A)
// Fonte de verdade: gateway/docs/VIEWER_API_CONTRACT.md
// Implementação: gateway/app/api/routes/viewer.py
//
// ESTES SÃO OS TIPOS DA API PYTHON. Não são os tipos de domínio do frontend —
// a conversão é feita em `src/lib/ocularViewerMappers.ts`.
// Nada aqui é inventado: cada campo/enum vem literalmente do contrato.
// ─────────────────────────────────────────────────────────────

// §3 — Enums

export type ApiProcessingStatus =
  | "RECEIVED"
  | "STORED"
  | "PROCESSING"
  | "READY"
  | "WARNING"
  | "FAILED"
  | "UNSUPPORTED";

export type ApiClinicalModality =
  | "OCT"
  | "FUNDUS"
  | "VISUAL_FIELD"
  | "TOPOGRAPHY"
  | "TOMOGRAPHY"
  | "ANGIOGRAPHY"
  | "BIOMETRY"
  | "DOCUMENT"
  | "UNKNOWN";

export type ApiLaterality = "OD" | "OS" | "OU" | "UNKNOWN";

export type ApiDerivativeType =
  | "THUMBNAIL"
  | "PREVIEW"
  | "VIEWER"
  | "FRAME"
  | "MANIFEST";

export type ApiInstanceClassification =
  | "RENDERABLE_2D"
  | "MULTIFRAME"
  | "DOCUMENT"
  | "UNSUPPORTED";

// §2 — Paginação por cursor (keyset, opaco)
export interface ApiPage<T> {
  items: T[];
  next_cursor: string | null;
  limit: number;
}

// §4 — Timeline
export interface ApiDevice {
  manufacturer: string | null;
  model: string | null;
}

export interface ApiTimelineItem {
  study_id: string;
  study_instance_uid: string | null;
  study_date: string | null;
  study_time: string | null;
  study_description: string | null;
  clinical_modality: ApiClinicalModality;
  dicom_modalities: string[];
  laterality: ApiLaterality;
  lateralities: string[];
  devices: ApiDevice[];
  processing_status: ApiProcessingStatus;
  series_ids: string[];
  series_count: number;
  instance_count: number;
  thumbnail_derivative_id: string | null;
  has_thumbnail: boolean;
}

export interface ApiTimelineResponse extends ApiPage<ApiTimelineItem> {
  patient_id: string;
}

// Patient summary — identificação clínica do Imaging Workspace.
// Fonte: PostgreSQL OCULAR via Gateway (tenant-scoped). Exatamente estes 5 campos;
// e-mail/telefone/status nunca são expostos.
export interface ApiPatientSummary {
  id: string;
  name: string;
  medical_record_number: string | null;
  dob: string | null; // "YYYY-MM-DD"
  sex: string | null;
}

// §4 — Study
export interface ApiStudyDetail {
  id: string;
  patient_id: string | null;
  exam_id: string | null;
  study_instance_uid: string | null;
  study_date: string | null;
  study_time: string | null;
  study_description: string | null;
  dicom_modality: string | null;
  clinical_modalities: ApiClinicalModality[];
  status: string;
  match_result: string | null;
  processing_status: ApiProcessingStatus;
  series_count: number;
  instance_count: number;
  received_at: string | null;
  updated_at: string | null;
}

// §4 — Series
export interface ApiSeriesSummary {
  id: string;
  study_id: string;
  series_instance_uid: string | null;
  series_number: number | null;
  series_description: string | null;
  dicom_modality: string | null;
  clinical_modality: ApiClinicalModality;
  laterality: ApiLaterality;
  device: ApiDevice | null;
  instance_count: number;
  processing_status: ApiProcessingStatus;
  thumbnail_derivative_id: string | null;
}

// §4 — Instance
export interface ApiInstanceSummary {
  id: string;
  series_id: string;
  study_id: string;
  sop_instance_uid: string | null;
  sop_class_uid: string | null;
  instance_number: number | null;
  rows: number | null;
  columns: number | null;
  number_of_frames: number | null;
  laterality: ApiLaterality;
  processing_status: ApiProcessingStatus;
  classification: ApiInstanceClassification;
  processing_error_code: string | null;
  thumbnail_derivative_id: string | null;
  preview_derivative_id: string | null;
}

// §25/§26 — FrameManifest (frame representativo técnico)
export interface ApiFrameManifest {
  frame_count: number;
  frame_indexes: { start: number; stop: number };
  representative_frame_index: number | null;
  strategy: string | null;
  strategy_note: string | null;
  pipeline_version: number | null;
}

export interface ApiImagingMetadata {
  modality: string | null;
  lateralities: string[];
  manufacturer: string | null;
  model: string | null;
  device_serial_number: string | null;
  station_name: string | null;
  rows: number | null;
  columns: number | null;
}

// §4/§5 (04E-C) — DerivativeSummary real.
// O item NÃO contém `instance_id`: a instância é informada pelo envelope da
// resposta (`ApiInstanceDerivativesResponse.instance_id`) ou pelo `InstanceDetail`.
// `width`, `height`, `frame_index` e `size_bytes` podem ser null.
export interface ApiDerivativeSummary {
  id: string;
  derivative_type: ApiDerivativeType;
  mime_type: string | null;
  width: number | null;
  height: number | null;
  frame_index: number | null;
  size_bytes: number | null;
  derivative_sha256: string | null;
  source_sha256: string | null;
  pipeline_name: string | null;
  pipeline_version: number | null;
  renderer_version: number | null;
  is_current: boolean;
  created_at: string;
}

// §2/§4 (04E-C) — Envelope real de
// `GET /api/v1/imaging/instances/{instance_id}/derivatives`.
// NÃO é paginado: não existe `next_cursor` nem `limit`.
export interface ApiInstanceDerivativesResponse {
  instance_id: string;
  items: ApiDerivativeSummary[];
}

export interface ApiInstanceDetail extends ApiInstanceSummary {
  transfer_syntax_uid: string | null;
  photometric_interpretation: string | null;
  bits_allocated: number | null;
  bits_stored: number | null;
  sha256: string | null;
  size_bytes: number | null;
  stored_at: string | null;
  processed_at: string | null;
  processing_pipeline_version: number | null;
  processing_warnings: string[];
  imaging_metadata: ApiImagingMetadata | null;
  frame_manifest: ApiFrameManifest | null;
  derivatives: ApiDerivativeSummary[];
}

// §4 — Access (signed URL temporária; TTL ~300s; nunca persistir/logar)
export interface ApiDerivativeAccess {
  derivative_id: string;
  derivative_type: ApiDerivativeType;
  url: string;
  method: string;
  expires_at: string;
  mime_type: string | null;
  width: number | null;
  height: number | null;
  frame_index: number | null;
  derivative_sha256: string | null;
}

// §5/§8 — Error envelope (mesmo padrão do Gateway)
export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    requestId?: string;
    correlationId?: string;
  };
}