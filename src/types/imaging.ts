// Tipos centrais do Imaging Core (Sprint 02).
// Modelo conceitual: Exam -> ImagingStudy -> ImagingSeries -> ImagingInstance -> Derivative.
// Mantido separado de clinical.ts para não misturar domínios.

export type ImagingSource =
  | "manual"
  | "upload"
  | "dicom"
  | "dicomweb"
  | "connector"
  | "api";

export type ImagingStatus =
  | "received"
  | "matching"
  | "matched"
  | "processing"
  | "ready"
  | "unmatched"
  | "error"
  | "archived";

export type IngestionStatus =
  | "received"
  | "validating"
  | "matching"
  | "processing"
  | "ready";

export type DerivativeType =
  | "thumbnail"
  | "preview"
  | "viewer"
  | "ai"
  | "retisync"
  | "other";

export interface ImagingStudy {
  id: string;
  organization_id: string;
  patient_id: string | null;
  exam_id: string | null;
  device_id: string | null;
  study_instance_uid: string | null;
  accession_number: string | null;
  study_date: string | null;
  study_time: string | null;
  study_description: string | null;
  modality: string | null;
  source: ImagingSource;
  status: ImagingStatus;
  match_result: string | null;
  match_confidence: number | null;
  patient_name_raw: string | null;
  patient_id_raw: string | null;
  patient_birth_date_raw: string | null;
  patient_sex_raw: string | null;
  metadata: Record<string, unknown> | null;
  received_at: string;
  created_at: string;
  updated_at: string | null;
  // Campos derivados (preenchidos em tempo de execução)
  series_count?: number;
  instance_count?: number;
}

export interface ImagingStudyInput {
  examId?: string | null;
  patientId?: string | null;
  deviceId?: string | null;
  studyInstanceUid?: string | null;
  accessionNumber?: string | null;
  studyDate?: string | null;
  studyTime?: string | null;
  studyDescription?: string | null;
  modality?: string | null;
  source?: ImagingSource;
  status?: ImagingStatus;
  patientNameRaw?: string | null;
  patientIdRaw?: string | null;
  patientBirthDateRaw?: string | null;
  patientSexRaw?: string | null;
  metadata?: Record<string, unknown> | null;
}

export interface ImagingSeries {
  id: string;
  organization_id: string;
  study_id: string;
  series_instance_uid: string | null;
  series_number: number | null;
  series_description: string | null;
  modality: string | null;
  body_part: string | null;
  laterality: string | null;
  instance_count: number;
  metadata: Record<string, unknown> | null;
  created_at: string;
  updated_at: string | null;
}

export interface ImagingSeriesInput {
  studyId: string;
  seriesInstanceUid?: string | null;
  seriesNumber?: number | null;
  seriesDescription?: string | null;
  modality?: string | null;
  bodyPart?: string | null;
  laterality?: string | null;
  metadata?: Record<string, unknown> | null;
}

export interface ImagingInstance {
  id: string;
  organization_id: string;
  study_id: string;
  series_id: string;
  sop_instance_uid: string | null;
  sop_class_uid: string | null;
  instance_number: number | null;
  storage_path: string;
  original_filename: string | null;
  mime_type: string | null;
  transfer_syntax_uid: string | null;
  rows: number | null;
  columns: number | null;
  photometric_interpretation: string | null;
  bits_allocated: number | null;
  bits_stored: number | null;
  number_of_frames: number | null;
  metadata: Record<string, unknown> | null;
  created_at: string;
  url?: string | null;
}

export interface ImagingInstanceInput {
  studyId: string;
  seriesId: string;
  storagePath: string;
  sopInstanceUid?: string | null;
  sopClassUid?: string | null;
  instanceNumber?: number | null;
  originalFilename?: string | null;
  mimeType?: string | null;
  transferSyntaxUid?: string | null;
  rows?: number | null;
  columns?: number | null;
  photometricInterpretation?: string | null;
  bitsAllocated?: number | null;
  bitsStored?: number | null;
  numberOfFrames?: number | null;
  metadata?: Record<string, unknown> | null;
}

export interface ImageDerivative {
  id: string;
  organization_id: string;
  instance_id: string;
  type: DerivativeType;
  storage_path: string;
  mime_type: string | null;
  width: number | null;
  height: number | null;
  created_at: string;
  url?: string | null;
}

/**
 * Modelo unificado entregue ao frontend. O Viewer e as galerias NÃO precisam
 * saber se a imagem veio de `exam_images` (legado) ou de `imaging_instances`.
 */
export interface ViewerImage {
  id: string;
  patientId: string | null;
  examId: string | null;
  studyId: string | null;
  seriesId: string | null;
  instanceId: string | null;
  filename: string;
  modality: string | null;
  eye: string | null;
  thumbnailUrl: string | null;
  previewUrl: string | null;
  originalUrl: string | null;
  seriesDescription: string | null;
  instanceNumber: number | null;
  numberOfFrames: number | null;
  createdAt: string;
  origin: "legacy" | "imaging";
}

/** Resultado do motor de correspondência de paciente (V1). */
export type MatchOutcome = "MATCHED" | "POSSIBLE_MATCH" | "UNMATCHED" | "CONFLICT";

export interface PatientMatchResult {
  outcome: MatchOutcome;
  confidence: number;
  patientId: string | null;
  patientName: string | null;
  medicalRecordNumber?: string | null;
  reasons: string[];
}

/** Contrato preparado para a futura integração Ocular AI. Não executa diagnóstico. */
export interface AIAnalysisRequest {
  organizationId: string;
  patientId: string | null;
  examId: string | null;
  studyId: string | null;
  seriesId: string | null;
  instanceIds: string[];
  modality: string | null;
  laterality: string | null;
}

/** Contrato preparado para o RetiSync consumir contexto de imagem real. */
export interface RetiSyncContext {
  patientId: string | null;
  examId: string | null;
  studyId: string | null;
  seriesId: string | null;
  instanceId: string | null;
  modality: string | null;
  laterality: string | null;
  performedAt: string | null;
}

// Estrutura usada pelo Viewer/Workspace para agrupar imagem por estudo e série.
export interface StudyWithSeries {
  study: ImagingStudy;
  series: Array<{
    series: ImagingSeries;
    instances: ViewerImage[];
  }>;
}

export interface ExamImaging {
  studies: StudyWithSeries[];
  legacy: ViewerImage[];
}