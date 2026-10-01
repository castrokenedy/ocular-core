import type { StatusTone } from "@/lib/clinicalStatus";
import type {
  ClinicalModality,
  Laterality,
  ProcessingStatus,
  TimelineCellStatus,
} from "@/types/imaging";

// ─────────────────────────────────────────────────────────────
// Modalidades clínicas (conceito clínico, nunca fabricante)
// ─────────────────────────────────────────────────────────────

/** Ordem canônica de exibição na timeline e nos filtros. */
export const CLINICAL_MODALITY_ORDER: ClinicalModality[] = [
  "OCT",
  "FUNDUS",
  "VISUAL_FIELD",
  "TOPOGRAPHY",
  "TOMOGRAPHY",
  "ANGIOGRAPHY",
  "BIOMETRY",
  "DOCUMENT",
  "UNKNOWN",
];

interface ModalityMeta {
  label: string;
  short: string;
  icon: string;
}

export const MODALITY_META: Record<ClinicalModality, ModalityMeta> = {
  OCT: { label: "OCT", short: "OCT", icon: "ri-scan-2-line" },
  FUNDUS: { label: "Retinografia (Fundus)", short: "FUNDUS", icon: "ri-eye-2-line" },
  VISUAL_FIELD: { label: "Campo Visual", short: "VF", icon: "ri-focus-3-line" },
  TOPOGRAPHY: { label: "Topografia", short: "TOPO", icon: "ri-landscape-line" },
  TOMOGRAPHY: { label: "Tomografia / Paquimetria", short: "TOMO", icon: "ri-stack-line" },
  ANGIOGRAPHY: { label: "Angiografia", short: "ANGIO", icon: "ri-drop-line" },
  BIOMETRY: { label: "Biometria", short: "BIO", icon: "ri-ruler-2-line" },
  DOCUMENT: { label: "Documento", short: "DOC", icon: "ri-file-text-line" },
  UNKNOWN: { label: "Não classificada", short: "?", icon: "ri-question-line" },
};

export function modalityMeta(m: ClinicalModality | null | undefined): ModalityMeta {
  return (m && MODALITY_META[m]) || { label: "—", short: "—", icon: "ri-question-line" };
}

// Normalização de strings DICOM/tipo de exame -> modalidade clínica.
// Conservadora: quando não há certeza, retorna null (a UI assume "não informada").
const MODALITY_PATTERNS: Array<{ match: RegExp; modality: ClinicalModality }> = [
  { match: /angio/i, modality: "ANGIOGRAPHY" },
  { match: /campo|campimetr|perimetr|visual\s*field|visual_field|\bvf\b/i, modality: "VISUAL_FIELD" },
  { match: /oct/i, modality: "OCT" },
  { match: /topo/i, modality: "TOPOGRAPHY" },
  { match: /tomo|paqui|pachy|pentacam/i, modality: "TOMOGRAPHY" },
  { match: /biometr/i, modality: "BIOMETRY" },
  { match: /retinog|fundus|fundo|retina|color|cfp/i, modality: "FUNDUS" },
  { match: /doc|laudo|report|pdf/i, modality: "DOCUMENT" },
];

export function normalizeModality(value: string | null | undefined): ClinicalModality | null {
  if (!value) return null;
  const raw = value.trim();
  if (!raw) return null;
  if (MODALITY_META[raw as ClinicalModality]) return raw as ClinicalModality;
  const found = MODALITY_PATTERNS.find((p) => p.match.test(raw));
  return found?.modality ?? null;
}

// ─────────────────────────────────────────────────────────────
// Lateralidade — nunca inferir quando não informada
// ─────────────────────────────────────────────────────────────

export const LATERALITY_OPTIONS: Laterality[] = ["OD", "OS", "OU", "NA"];

export function parseLaterality(value: string | null | undefined): Laterality {
  const v = (value ?? "").trim().toUpperCase();
  if (v === "OD" || v === "OS" || v === "OU") return v;
  return "NA";
}

export function lateralityLabel(l: Laterality | null | undefined): string {
  switch (l) {
    case "OD":
      return "OD — olho direito";
    case "OS":
      return "OS — olho esquerdo";
    case "OU":
      return "OU — ambos";
    default:
      return "Lateralidade não informada";
  }
}

export function lateralityShort(l: Laterality | null | undefined): string {
  return l && l !== "NA" ? l : "—";
}

// ─────────────────────────────────────────────────────────────
// Status de processamento (vindo do futuro Processing Worker)
// ─────────────────────────────────────────────────────────────

interface ProcessingMeta {
  label: string;
  tone: StatusTone;
  icon: string;
  description: string;
}

export const PROCESSING_STATUS_META: Record<ProcessingStatus, ProcessingMeta> = {
  RECEIVED: {
    label: "Recebido",
    tone: "secondary",
    icon: "ri-inbox-2-line",
    description: "Recebido pelo Gateway, aguardando validação.",
  },
  STORED: {
    label: "Armazenado",
    tone: "secondary",
    icon: "ri-hard-drive-2-line",
    description: "Persistido no Object Storage.",
  },
  PROCESSING: {
    label: "Processando",
    tone: "secondary",
    icon: "ri-loader-4-line",
    description: "Em processamento assíncrono (worker).",
  },
  READY: {
    label: "Pronto",
    tone: "primary",
    icon: "ri-checkbox-circle-line",
    description: "Disponível para visualização.",
  },
  WARNING: {
    label: "Atenção",
    tone: "warning",
    icon: "ri-alert-line",
    description: "Concluído com avisos.",
  },
  FAILED: {
    label: "Falhou",
    tone: "danger",
    icon: "ri-close-circle-line",
    description: "Falha no processamento.",
  },
  UNSUPPORTED: {
    label: "Não suportado",
    tone: "neutral",
    icon: "ri-file-unknow-line",
    description: "Formato sem visualização disponível neste momento.",
  },
};

export function processingStatusMeta(status: string | null | undefined): ProcessingMeta {
  return (
    PROCESSING_STATUS_META[status as ProcessingStatus] ?? {
      label: status || "—",
      tone: "neutral" as StatusTone,
      icon: "ri-question-line",
      description: "Estado não informado.",
    }
  );
}

// ─────────────────────────────────────────────────────────────
// Estados visuais da célula da timeline
// Não depender apenas de cor: cada estado tem forma/ícone distinto.
// ─────────────────────────────────────────────────────────────

interface TimelineCellMeta {
  label: string;
  icon: string;
  /** Forma do marcador — ajuda a não depender só de cor. */
  shape: "solid" | "selected" | "processing" | "warning" | "dash";
  /** Classes do marcador (tokens de tema). */
  markerClass: string;
  /** Classes do rótulo/ícone. */
  textClass: string;
}

export const TIMELINE_CELL_META: Record<TimelineCellStatus, TimelineCellMeta> = {
  available: {
    label: "Disponível",
    icon: "ri-checkbox-blank-circle-fill",
    shape: "solid",
    markerClass: "bg-primary-500",
    textClass: "text-primary-600",
  },
  selected: {
    label: "Selecionado",
    icon: "ri-record-circle-line",
    shape: "selected",
    markerClass: "bg-primary-500 ring-2 ring-accent-400",
    textClass: "text-accent-600",
  },
  processing: {
    label: "Processando",
    icon: "ri-loader-4-line",
    shape: "processing",
    markerClass: "border border-secondary-400 bg-secondary-100",
    textClass: "text-secondary-600",
  },
  warning: {
    label: "Atenção",
    icon: "ri-alert-line",
    shape: "warning",
    markerClass: "bg-amber-500",
    textClass: "text-amber-600",
  },
  unavailable: {
    label: "Indisponível",
    icon: "ri-subtract-line",
    shape: "dash",
    markerClass: "bg-background-300",
    textClass: "text-foreground-400",
  },
};

export function timelineCellMeta(status: TimelineCellStatus | null | undefined): TimelineCellMeta {
  return TIMELINE_CELL_META[status ?? "unavailable"];
}

/** Converte o status de um estudo de imagem no estado visual da timeline. */
export function studyStatusToCellStatus(status: string | null | undefined): TimelineCellStatus {
  switch (status) {
    case "error":
    case "unmatched":
      return "warning";
    case "received":
    case "matching":
    case "processing":
      return "processing";
    case "ready":
    case "matched":
      return "available";
    case "archived":
      return "unavailable";
    default:
      return "available";
  }
}

/** Converte o status de um exame clínico no estado visual da timeline. */
export function examStatusToCellStatus(status: string | null | undefined): TimelineCellStatus {
  switch (status) {
    case "cancelled":
    case "error":
      return "warning";
    case "scheduled":
      return "unavailable";
    case "received":
    case "processing":
      return "processing";
    case "ready":
    case "reported":
    case "signed":
      return "available";
    default:
      return "available";
  }
}

/**
 * Converte o ProcessingStatus do Viewer API no estado visual da célula.
 * §3 (contrato): status agregado PROCESSING / READY / WARNING / FAILED / UNSUPPORTED.
 */
export function processingStatusToCellStatus(
  status: ProcessingStatus | string | null | undefined
): TimelineCellStatus {
  switch (status) {
    case "PROCESSING":
    case "RECEIVED":
    case "STORED":
      return "processing";
    case "READY":
      return "available";
    case "WARNING":
      return "warning";
    case "FAILED":
      return "warning";
    case "UNSUPPORTED":
      return "unavailable";
    default:
      return "unavailable";
  }
}

const CELL_PRIORITY: Record<TimelineCellStatus, number> = {
  warning: 4,
  processing: 3,
  selected: 2,
  available: 1,
  unavailable: 0,
};

/** Mescla dois estados preservando o mais relevante clinicamente. */
export function worstCellStatus(
  a: TimelineCellStatus | undefined,
  b: TimelineCellStatus
): TimelineCellStatus {
  if (!a) return b;
  return CELL_PRIORITY[b] > CELL_PRIORITY[a] ? b : a;
}

/** Mescla lateralidades: OD + OS -> OU, preservando "não informada". */
export function mergeLaterality(a: Laterality, b: Laterality): Laterality {
  if (a === b) return a;
  if (a === "NA") return b;
  if (b === "NA") return a;
  if ((a === "OD" && b === "OS") || (a === "OS" && b === "OD")) return "OU";
  if (a === "OU" || b === "OU") return "OU";
  return a;
}