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
  // Sprint 04E-B — enriquecimento via Viewer API (quando disponível)
  processing_status?: ProcessingStatus;
  clinical_modalities?: ClinicalModality[];
  devices?: Array<{ manufacturer: string | null; model: string | null }>;
  source_api?: "python" | "readdy";
  laterality?: Laterality;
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
  // Sprint 04E-B — proveniência real via Viewer API (derivatives / processamento)
  sopInstanceUid?: string | null;
  thumbnailDerivativeId?: string | null;
  previewDerivativeId?: string | null;
  processingStatus?: ProcessingStatus;
  classification?: string | null;
  frameManifest?: FrameManifest | null;
  imagingMetadata?: ViewportImagingMetadata | null;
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

/**
 * Fonte de dados unificada do Clinical Imaging Workspace (Sprint 04E-B).
 * Abstrai o transporte: Viewer API Python (primário, quando configurado) ou
 * Readdy Backend (fallback legado). Os componentes NÃO sabem qual está ativo.
 */
export interface ImagingWorkspaceSource {
  groups: StudyWithSeries[];
  legacy: ViewerImage[];
  timeline: ImagingTimeline;
  loading: boolean;
  error: string | null;
  /** Status HTTP real do erro do Gateway (401/403/404/5xx), quando disponível. */
  errorStatus: number | null;
  reload: () => void;
  source: "python" | "readdy";
  configured: boolean;
  hasMoreTimeline: boolean;
  loadMoreTimeline: () => void;
  loadingMoreTimeline: boolean;
  loadSeries: (studyId: string) => void;
  loadInstances: (seriesId: string) => void;
  seriesLoading: Record<string, boolean>;
  instancesLoading: Record<string, boolean>;
}

// ─────────────────────────────────────────────────────────────
// Sprint 05 — OCULAR CLINICAL IMAGING WORKSPACE (Viewer UX Foundation)
// Contratos de frontend para o futuro Viewer clínico. NÃO implementam
// processamento DICOM, IA, RetiSync real ou registro anatômico.
// ─────────────────────────────────────────────────────────────

/**
 * Conceito clínico de modalidade — nunca fabricante nem modalidade DICOM crua.
 * A ordem canônica de exibição na timeline está em `CLINICAL_MODALITY_ORDER`.
 */
export type ClinicalModality =
  | "OCT"
  | "FUNDUS"
  | "VISUAL_FIELD"
  | "TOPOGRAPHY"
  | "TOMOGRAPHY"
  | "ANGIOGRAPHY"
  | "BIOMETRY"
  | "DOCUMENT"
  | "UNKNOWN";

/**
 * Lateralidade clínica. "NA" = não informada.
 * A UI NUNCA deve inferir lateralidade quando a metadata não informar.
 */
export type Laterality = "OD" | "OS" | "OU" | "NA";

/**
 * Estado de processamento que virá do futuro Processing Worker (Gateway).
 * A UI apenas exibe — não cria processamento.
 */
export type ProcessingStatus =
  | "RECEIVED"
  | "STORED"
  | "PROCESSING"
  | "READY"
  | "WARNING"
  | "FAILED"
  | "UNSUPPORTED";

/** Estado visual de uma célula da matriz longitudinal. */
export type TimelineCellStatus =
  | "available"
  | "selected"
  | "processing"
  | "warning"
  | "unavailable";

/** Uma entrada longitudinal por (data, modalidade). */
export interface ImagingTimelineEntry {
  id: string;
  date: string; // YYYY-MM-DD
  occurredAt: string; // ISO
  modality: ClinicalModality | null;
  laterality: Laterality;
  status: TimelineCellStatus;
  deviceId: string | null;
  studyIds: string[];
  examIds: string[];
  // Sprint 04E-B — campos reais do Viewer API (timeline é a autoridade)
  studyInstanceUid?: string | null;
  studyTime?: string | null;
  studyDescription?: string | null;
  dicomModalities?: string[];
  lateralities?: string[];
  devices?: Array<{ manufacturer: string | null; model: string | null }>;
  seriesIds?: string[];
  seriesCount?: number;
  instanceCount?: number;
  thumbnailDerivativeId?: string | null;
  hasThumbnail?: boolean;
  processingStatus?: ProcessingStatus;
  source?: "python" | "readdy";
}

/** Modelo entregue ao painel de timeline. */
export interface ImagingTimeline {
  entries: ImagingTimelineEntry[];
  modalities: ClinicalModality[];
  dates: string[];
  /** Sprint 04E-B — paginação por cursor do Viewer API. */
  nextCursor?: string | null;
  hasMore?: boolean;
  source?: "python" | "readdy";
}

/** Layouts de múltiplos viewports (arquitetura pronta para 1..4 viewports). */
export type ViewportLayout = "1x1" | "1x2" | "2x1" | "2x2" | "3x1";

/** Estado de carga do viewport (nunca fingir que existe imagem). */
export type ViewerLoadState =
  | "EMPTY"
  | "LOADING"
  | "PROCESSING"
  | "READY"
  | "ERROR"
  | "UNSUPPORTED";

/** Frame manifest: frame representativo técnico (NÃO é resumo clínico do volume). */
export interface FrameManifest {
  frameCount: number;
  representativeFrameIndex: number | null;
  strategy: string | null;
  strategyNote: string | null;
}

/** Metadata técnica do equipamento (do Viewer API). */
export interface ViewportImagingMetadata {
  manufacturer: string | null;
  model: string | null;
  deviceSerialNumber: string | null;
  stationName: string | null;
}

/** Dataset exibido por um viewport — sempre derivado de IDs/URLs reais. */
export interface ViewportDataset {
  studyId: string;
  seriesId: string | null;
  instanceId: string | null;
  modality: ClinicalModality | null;
  laterality: Laterality;
  performedAt: string | null;
  deviceName: string | null;
  url: string | null;
  originalUrl: string | null;
  frameCount: number | null;
  instanceNumber: number | null;
  // Sprint 04E-B — renderização via derivatives (THUMBNAIL/PREVIEW) + estado real
  previewDerivativeId?: string | null;
  thumbnailDerivativeId?: string | null;
  processingStatus?: ProcessingStatus;
  classification?: string | null;
  frameManifest?: FrameManifest | null;
}

/** Um viewport da grade. zoom é estado de UI. */
export interface ViewerViewport {
  id: string;
  dataset: ViewportDataset | null;
  zoom: number;
}

/** Seleção de estudos para comparação (2–4). */
export interface CompareSelection {
  studyIds: string[];
  examIds: string[];
}

/** Eixos que VIEWPORT SYNCHRONIZATION poderá sincronizar no futuro. */
export type ViewportSyncAxis = "zoom" | "pan" | "frame" | "slice" | "crosshair";

export interface ViewportSyncState {
  enabled: boolean;
  axes: ViewportSyncAxis[];
}

/** Modos futuros do RetiSync dentro do Compare Workspace. */
export type RetiSyncMode =
  | "side-by-side"
  | "overlay"
  | "flicker"
  | "difference"
  | "smart-alignment"
  | "roi-tracking";

export interface RetiSyncModeMeta {
  key: RetiSyncMode;
  label: string;
  icon: string;
  ready: boolean;
  description: string;
}

/** Definição dos workspaces clínicos da sidebar esquerda. */
export type ClinicalWorkspaceGroup =
  | "general"
  | "retina"
  | "glaucoma"
  | "cornea"
  | "anterior"
  | "documents";

export interface ClinicalWorkspaceItem {
  key: string;
  label: string;
  icon: string;
  ready: boolean;
  /** Rota real opcional (ex.: módulo de laudos já existente). */
  route?: string;
}

export interface ClinicalWorkspaceSection {
  key: ClinicalWorkspaceGroup;
  label: string;
  icon: string;
  items: ClinicalWorkspaceItem[];
}