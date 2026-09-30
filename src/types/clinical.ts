// Tipos centrais das entidades clínicas do OCULAR Clinical Core.
// Reutilizados por services, hooks e componentes para evitar duplicação.

export type Eye = "OD" | "OS" | "OU" | "NA";

export type ExamStatus =
  | "scheduled"
  | "received"
  | "processing"
  | "ready"
  | "reported"
  | "signed"
  | "cancelled"
  | "error";

export type ReportStatus = "draft" | "review" | "signed";

export type ExamSource =
  | "manual"
  | "upload"
  | "dicom"
  | "dicomweb"
  | "connector"
  | "api";

export interface Patient {
  id: string;
  organization_id?: string | null;
  name: string;
  medical_record_number?: string | null;
  dob?: string | null;
  sex?: string | null;
  email?: string | null;
  phone?: string | null;
  notes?: string | null;
  last_exam?: string | null;
  exam_count?: number | null;
  status: string;
  created_at?: string;
  updated_at?: string | null;
}

export interface PatientInput {
  name: string;
  dob?: string | null;
  sex?: string | null;
  status?: string;
  email?: string | null;
  phone?: string | null;
  notes?: string | null;
}

export interface Exam {
  id: string;
  organization_id?: string | null;
  patient_id: string | null;
  type: string;
  modality: string | null;
  eye: Eye | null;
  status: ExamStatus;
  performed_at?: string | null;
  device?: string | null;
  device_id?: string | null;
  accession_number?: string | null;
  study_instance_uid?: string | null;
  source?: ExamSource | null;
  observations?: string | null;
  thumbnail?: string | null;
  full_image?: string | null;
  report_status?: ReportStatus | null;
  ai_status?: string | null;
  ai_confidence?: number | null;
  partner_doctor?: string | null;
  fileserver?: string | null;
  session_id?: string | null;
  created_at?: string;
  updated_at?: string | null;
}

export interface ExamInput {
  patientId: string;
  type: string;
  modality: string;
  eye: Eye;
  performedAt: string;
  device?: string | null;
  observations?: string | null;
  source?: ExamSource;
}

export interface ExamImage {
  id: string;
  organization_id?: string | null;
  patient_id: string | null;
  exam_id: string;
  storage_path: string;
  filename: string;
  mime_type: string | null;
  size: number | null;
  width?: number | null;
  height?: number | null;
  modality: string | null;
  eye: Eye | null;
  is_primary: boolean;
  source: string | null;
  created_at: string;
  // preenchido em tempo de execução com a URL assinada
  url?: string | null;
}

export interface Report {
  id: string;
  organization_id?: string | null;
  patient: string | null;
  patient_id: string | null;
  exam: string | null;
  exam_id: string | null;
  type: string | null;
  physician: string | null;
  physician_id?: string | null;
  partner_doctor: string | null;
  template_id?: string | null;
  status: ReportStatus;
  findings: string | null;
  impression: string | null;
  conduct: string | null;
  diagnosis: string | null;
  recommendations: string | null;
  exam_date?: string | null;
  signed_at?: string | null;
  updated?: string | null;
  created_at?: string;
  updated_at?: string | null;
}

export interface TimelineEvent {
  id: string;
  organization_id?: string | null;
  patient_id: string | null;
  event_type: string | null;
  entity_type: string | null;
  entity_id: string | null;
  title: string | null;
  description: string | null;
  eye?: string | null;
  physician?: string | null;
  type?: string | null;
  occurred_at: string;
  metadata?: Record<string, unknown> | null;
}

export interface Device {
  id: string;
  organization_id?: string | null;
  manufacturer: string | null;
  model: string | null;
  serial: string | null;
  unit: string | null;
  room: string | null;
  status: string | null;
  last_communication: string | null;
  integration: string | null;
  maintenance: string | null;
  station_name?: string | null;
  ae_title?: string | null;
  ip_address?: string | null;
  last_seen_at?: string | null;
  integration_type?: string | null;
  modality?: string | null;
  updated_at?: string | null;
}