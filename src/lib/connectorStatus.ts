import type { StatusTone } from "@/lib/clinicalStatus";
import type {
  ConnectorStatus,
  IngestionStatus,
  ProcessingJobStatus,
} from "@/types/connector";

interface StatusMeta {
  label: string;
  tone: StatusTone;
  icon: string;
}

// Configuração centralizada dos estados do pipeline de integração.
// Não duplicar essas strings nos componentes.

export const CONNECTOR_STATUS: Record<ConnectorStatus, StatusMeta> = {
  registered: { label: "Registrado", tone: "secondary", icon: "ri-file-add-line" },
  online: { label: "Online", tone: "success", icon: "ri-wifi-line" },
  offline: { label: "Offline", tone: "neutral", icon: "ri-wifi-off-line" },
  degraded: { label: "Instável", tone: "warning", icon: "ri-signal-tower-line" },
  revoked: { label: "Revogado", tone: "danger", icon: "ri-forbid-2-line" },
  unknown: { label: "Sem status", tone: "neutral", icon: "ri-question-line" },
};

export function connectorStatusMeta(status: string | null | undefined): StatusMeta {
  return CONNECTOR_STATUS[(status as ConnectorStatus) ?? "unknown"] ?? {
    label: status || "—",
    tone: "neutral",
    icon: "ri-question-line",
  };
}

/**
 * Saúde real do conector baseada no último heartbeat (last_seen_at).
 * Sem heartbeat não inventamos "Online" — mostramos que nunca comunicou.
 */
export function connectorHealth(connector: {
  status?: string | null;
  last_seen_at?: string | null;
}): StatusMeta {
  if (connector.status === "revoked") return CONNECTOR_STATUS.revoked;
  if (!connector.last_seen_at) {
    return { label: "Nunca comunicou", tone: "neutral", icon: "ri-wifi-off-line" };
  }
  const seen = new Date(connector.last_seen_at).getTime();
  if (Number.isNaN(seen)) return { label: "Sem comunicação", tone: "neutral", icon: "ri-wifi-off-line" };
  const minutes = (Date.now() - seen) / 60000;
  if (minutes < 3) return { label: "Online agora", tone: "success", icon: "ri-wifi-line" };
  if (minutes < 60) return { label: `Ativo há ${Math.round(minutes)} min`, tone: "success", icon: "ri-wifi-line" };
  if (minutes < 60 * 24) {
    return { label: `Visto há ${Math.round(minutes / 60)} h`, tone: "warning", icon: "ri-time-line" };
  }
  return { label: "Sem comunicação", tone: "danger", icon: "ri-wifi-off-line" };
}

export const INGESTION_STATUS: Record<IngestionStatus, StatusMeta> = {
  created: { label: "Criada", tone: "secondary", icon: "ri-file-add-line" },
  receiving: { label: "Recebendo", tone: "secondary", icon: "ri-download-cloud-2-line" },
  validating: { label: "Validando", tone: "secondary", icon: "ri-shield-check-line" },
  matching: { label: "Identificando", tone: "warning", icon: "ri-search-eye-line" },
  processing: { label: "Processando", tone: "secondary", icon: "ri-loader-4-line" },
  ready: { label: "Pronta", tone: "primary", icon: "ri-checkbox-circle-line" },
  unmatched: { label: "Sem correspondência", tone: "warning", icon: "ri-user-unfollow-line" },
  error: { label: "Erro", tone: "danger", icon: "ri-error-warning-line" },
  completed: { label: "Concluída", tone: "success", icon: "ri-check-double-line" },
  duplicate: { label: "Duplicada (ignorada)", tone: "neutral", icon: "ri-file-copy-line" },
};

export function ingestionStatusMeta(status: string | null | undefined): StatusMeta {
  return INGESTION_STATUS[(status as IngestionStatus) ?? "created"] ?? {
    label: status || "—",
    tone: "neutral",
    icon: "ri-question-line",
  };
}

// Pipeline de ingestão assíncrona documentado (preparação para o Ocular Gateway).
export const INGESTION_PIPELINE: Array<{ key: IngestionStatus; label: string; icon: string }> = [
  { key: "created", label: "Criada", icon: "ri-file-add-line" },
  { key: "receiving", label: "Recebendo", icon: "ri-download-cloud-2-line" },
  { key: "validating", label: "Validando", icon: "ri-shield-check-line" },
  { key: "matching", label: "Identificando paciente", icon: "ri-search-eye-line" },
  { key: "processing", label: "Processando", icon: "ri-loader-4-line" },
  { key: "ready", label: "Pronta", icon: "ri-checkbox-circle-line" },
];

export const PROCESSING_JOB_STATUS: Record<ProcessingJobStatus, StatusMeta> = {
  queued: { label: "Na fila", tone: "secondary", icon: "ri-stack-line" },
  running: { label: "Processando", tone: "primary", icon: "ri-loader-4-line" },
  retrying: { label: "Reprocessando", tone: "warning", icon: "ri-restart-line" },
  succeeded: { label: "Concluído", tone: "success", icon: "ri-check-double-line" },
  failed: { label: "Falhou", tone: "danger", icon: "ri-error-warning-line" },
  cancelled: { label: "Cancelado", tone: "neutral", icon: "ri-close-circle-line" },
};

export function jobStatusMeta(status: string | null | undefined): StatusMeta {
  return PROCESSING_JOB_STATUS[(status as ProcessingJobStatus) ?? "queued"] ?? {
    label: status || "—",
    tone: "neutral",
    icon: "ri-question-line",
  };
}

export const CREDENTIAL_STATUS: Record<string, StatusMeta> = {
  active: { label: "Ativa", tone: "success", icon: "ri-key-2-line" },
  revoked: { label: "Revogada", tone: "danger", icon: "ri-forbid-2-line" },
};

export function credentialStatusMeta(status: string | null | undefined): StatusMeta {
  return CREDENTIAL_STATUS[status ?? "active"] ?? {
    label: status || "—",
    tone: "neutral",
    icon: "ri-key-line",
  };
}

// Tipos de job de processamento assíncrono previstos na arquitetura.
export const PROCESSING_JOB_TYPES = [
  "thumbnail.generate",
  "preview.generate",
  "study.normalize",
  "patient.match",
  "ai.enqueue",
  "retisync.enqueue",
  "study.finalize",
] as const;

export const PROCESSING_JOB_TYPE_LABELS: Record<string, string> = {
  "thumbnail.generate": "Gerar miniatura",
  "preview.generate": "Gerar pré-visualização",
  "study.normalize": "Normalizar estudo",
  "patient.match": "Identificar paciente",
  "ai.enqueue": "Enfileirar Ocular AI",
  "retisync.enqueue": "Enfileirar RetiSync",
  "study.finalize": "Finalizar estudo",
};

export function jobTypeLabel(type: string | null | undefined): string {
  if (!type) return "—";
  return PROCESSING_JOB_TYPE_LABELS[type] ?? type;
}