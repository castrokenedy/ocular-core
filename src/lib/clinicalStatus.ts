import type { ExamStatus, ReportStatus } from "@/types/clinical";

export type StatusTone =
  | "primary"
  | "accent"
  | "secondary"
  | "success"
  | "warning"
  | "danger"
  | "neutral";

interface StatusMeta {
  label: string;
  tone: StatusTone;
  icon: string;
}

// Configuração centralizada dos estados. Não duplicar essas strings nos componentes.
export const EXAM_STATUS: Record<ExamStatus, StatusMeta> = {
  scheduled: { label: "Agendado", tone: "neutral", icon: "ri-calendar-line" },
  received: { label: "Recebido", tone: "secondary", icon: "ri-inbox-2-line" },
  processing: { label: "Processando", tone: "secondary", icon: "ri-loader-4-line" },
  ready: { label: "Pronto", tone: "primary", icon: "ri-checkbox-circle-line" },
  reported: { label: "Laudado", tone: "accent", icon: "ri-file-text-line" },
  signed: { label: "Assinado", tone: "success", icon: "ri-shield-check-line" },
  cancelled: { label: "Cancelado", tone: "danger", icon: "ri-close-circle-line" },
  error: { label: "Erro", tone: "danger", icon: "ri-error-warning-line" },
};

export function examStatusMeta(status: string | null | undefined): StatusMeta {
  return EXAM_STATUS[(status as ExamStatus) ?? "ready"] ?? {
    label: status || "—",
    tone: "neutral",
    icon: "ri-question-line",
  };
}

export const REPORT_STATUS: Record<ReportStatus, StatusMeta> = {
  draft: { label: "Rascunho", tone: "secondary", icon: "ri-draft-line" },
  review: { label: "Aguardando Revisão", tone: "warning", icon: "ri-eye-line" },
  signed: { label: "Assinado", tone: "success", icon: "ri-shield-check-line" },
};

export function reportStatusMeta(status: string | null | undefined): StatusMeta {
  return REPORT_STATUS[(status as ReportStatus) ?? "draft"] ?? {
    label: status || "—",
    tone: "neutral",
    icon: "ri-question-line",
  };
}

export const EXAM_TYPES = [
  "OCT",
  "Retinografia",
  "Campo Visual",
  "Angiografia",
  "Biometria",
  "Topografia",
  "Paquimetria",
  "Outro",
] as const;

export const MODALITIES = [
  "OCT",
  "Retinografia",
  "Campo Visual",
  "Angiografia",
  "Biometria",
  "Topografia",
  "Paquimetria",
  "Outro",
] as const;

export const EYES = ["OD", "OS", "OU", "NA"] as const;

export const EXAM_SOURCES = [
  "manual",
  "upload",
  "dicom",
  "dicomweb",
  "connector",
  "api",
] as const;

export const PATIENT_STATUSES = ["Novo", "Ativo", "Retorno"] as const;

// Categorias de evento da timeline clínica.
export const TIMELINE_CATEGORIES: Record<string, { label: string; tone: string; icon: string; group: string }> = {
  "patient.created": { label: "Paciente", tone: "bg-secondary-100 text-secondary-700", icon: "ri-user-add-line", group: "Paciente" },
  "patient.updated": { label: "Paciente", tone: "bg-secondary-100 text-secondary-700", icon: "ri-user-settings-line", group: "Paciente" },
  "exam.created": { label: "Exame", tone: "bg-primary-100 text-primary-700", icon: "ri-scan-2-line", group: "Exame" },
  "image.uploaded": { label: "Imagem", tone: "bg-accent-100 text-accent-700", icon: "ri-image-add-line", group: "Imagem" },
  "report.created": { label: "Laudo", tone: "bg-secondary-100 text-secondary-700", icon: "ri-file-text-line", group: "Laudo" },
  "report.updated": { label: "Laudo", tone: "bg-secondary-100 text-secondary-700", icon: "ri-file-edit-line", group: "Laudo" },
  "report.signed": { label: "Laudo", tone: "bg-primary-100 text-primary-700", icon: "ri-shield-check-line", group: "Laudo" },
  // Legado (eventos antigos migrados dos mocks)
  consultation: { label: "Consulta", tone: "bg-secondary-100 text-secondary-700", icon: "ri-stethoscope-line", group: "Consulta" },
  oct: { label: "OCT", tone: "bg-primary-100 text-primary-700", icon: "ri-scan-2-line", group: "Exame" },
  retinography: { label: "Retinografia", tone: "bg-accent-100 text-accent-700", icon: "ri-image-2-line", group: "Exame" },
  report: { label: "Laudo", tone: "bg-secondary-100 text-secondary-700", icon: "ri-file-text-line", group: "Laudo" },
  ai: { label: "IA", tone: "bg-accent-100 text-accent-700", icon: "ri-brain-line", group: "IA" },
  retisync: { label: "RetiSync", tone: "bg-primary-100 text-primary-700", icon: "ri-time-line", group: "RetiSync" },
};

export function timelineMeta(eventType: string | null | undefined) {
  return (
    TIMELINE_CATEGORIES[eventType ?? ""] ?? {
      label: "Evento",
      tone: "bg-background-100 text-foreground-600",
      icon: "ri-record-circle-line",
      group: "Geral",
    }
  );
}