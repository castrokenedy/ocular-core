import type { ImagingSource, ImagingStatus, DerivativeType, IngestionStatus } from "@/types/imaging";
import type { StatusTone } from "@/lib/clinicalStatus";

interface StatusMeta {
  label: string;
  tone: StatusTone;
  icon: string;
}

// Configuração centralizada dos estados de imagem. Não duplicar strings nos componentes.
export const IMAGING_STATUS: Record<ImagingStatus, StatusMeta> = {
  received: { label: "Recebido", tone: "secondary", icon: "ri-inbox-2-line" },
  matching: { label: "Identificando", tone: "warning", icon: "ri-search-eye-line" },
  matched: { label: "Identificado", tone: "primary", icon: "ri-user-follow-line" },
  processing: { label: "Processando", tone: "secondary", icon: "ri-loader-4-line" },
  ready: { label: "Pronto", tone: "primary", icon: "ri-checkbox-circle-line" },
  unmatched: { label: "Sem correspondência", tone: "warning", icon: "ri-user-unfollow-line" },
  error: { label: "Erro", tone: "danger", icon: "ri-error-warning-line" },
  archived: { label: "Arquivado", tone: "neutral", icon: "ri-archive-line" },
};

export function imagingStatusMeta(status: string | null | undefined): StatusMeta {
  return IMAGING_STATUS[(status as ImagingStatus) ?? "received"] ?? {
    label: status || "—",
    tone: "neutral",
    icon: "ri-question-line",
  };
}

export const IMAGING_SOURCE_LABELS: Record<ImagingSource, string> = {
  manual: "Manual",
  upload: "Upload",
  dicom: "DICOM",
  dicomweb: "DICOMweb",
  connector: "Conector Ocular",
  api: "API",
};

export function imagingSourceLabel(source: string | null | undefined): string {
  return IMAGING_SOURCE_LABELS[(source as ImagingSource) ?? "upload"] ?? source ?? "—";
}

export const DERIVATIVE_TYPE_LABELS: Record<DerivativeType, string> = {
  thumbnail: "Miniatura",
  preview: "Pré-visualização",
  viewer: "Visualizador",
  ai: "IA",
  retisync: "RetiSync",
  other: "Outro",
};

// Pipeline de ingestão documentado (preparação para o Ocular Gateway).
export const INGESTION_PIPELINE: Array<{ key: IngestionStatus; label: string; icon: string }> = [
  { key: "received", label: "Recebido", icon: "ri-inbox-2-line" },
  { key: "validating", label: "Validando", icon: "ri-shield-check-line" },
  { key: "matching", label: "Identificando paciente", icon: "ri-search-eye-line" },
  { key: "processing", label: "Processando", icon: "ri-loader-4-line" },
  { key: "ready", label: "Pronto", icon: "ri-checkbox-circle-line" },
];

// Integração de equipamentos (Device Integration Center).
export const DEVICE_INTEGRATION_TYPES = [
  "manual",
  "dicom",
  "dicomweb",
  "connector",
  "api",
  "folder",
] as const;

export const DEVICE_INTEGRATION_LABELS: Record<string, string> = {
  manual: "Manual",
  dicom: "DICOM",
  dicomweb: "DICOMweb",
  connector: "Conector Ocular",
  api: "API",
  folder: "Pasta monitorada",
};

export function deviceIntegrationLabel(value: string | null | undefined): string {
  if (!value) return "Não configurado";
  return DEVICE_INTEGRATION_LABELS[value] ?? value;
}

/**
 * Sem heartbeat real de equipamento, o Ocular NÃO pode afirmar "Online".
 * Exibimos "Status não monitorado" em vez de inventar conectividade.
 */
export const DEVICE_MONITORING_LABEL = "Status não monitorado";