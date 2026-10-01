import { normalizeModality, parseLaterality } from "@/lib/imagingModalities";
import type {
  ClinicalModality,
  ImagingStudy,
  Laterality,
  ProcessingStatus,
  StudyWithSeries,
  ViewerLoadState,
  ViewportDataset,
} from "@/types/imaging";

/**
 * Camada de serviço do Viewer.
 * Transforma o modelo real (StudyWithSeries -> ViewerImage, com URLs assinadas
 * já resolvidas) em datasets de viewport. NÃO interpreta DICOM e NÃO gera
 * derivados — apenas consome o que existe.
 */

export const MIN_COMPARE = 2;
export const MAX_COMPARE = 4;

function pickSeries(group: StudyWithSeries, laterality?: Laterality) {
  const withImages = group.series.filter((s) => s.instances.length > 0);
  if (withImages.length === 0) return null;
  if (laterality && laterality !== "NA") {
    const match = withImages.find((s) => parseLaterality(s.series.laterality) === laterality);
    if (match) return match;
  }
  return withImages[0];
}

/** Constrói o dataset do viewport a partir de um estudo real (com URLs). */
export function studyToDataset(
  group: StudyWithSeries,
  opts: { deviceName?: string | null; laterality?: Laterality } = {}
): ViewportDataset | null {
  const { study } = group;
  const picked = pickSeries(group, opts.laterality);
  if (!picked) return null;

  const instance = picked.instances[0];
  const url = instance.previewUrl ?? instance.thumbnailUrl ?? instance.originalUrl ?? null;

  return {
    studyId: study.id,
    seriesId: picked.series.id,
    instanceId: instance.instanceId ?? instance.id,
    modality: normalizeModality(picked.series.modality ?? study.modality),
    laterality: parseLaterality(picked.series.laterality),
    performedAt: study.study_date ?? study.received_at,
    deviceName: opts.deviceName ?? null,
    url,
    originalUrl: instance.originalUrl ?? null,
    frameCount: instance.numberOfFrames ?? null,
    instanceNumber: instance.instanceNumber ?? null,
    // Sprint 04E-B — renderização via derivatives do Viewer API
    previewDerivativeId: instance.previewDerivativeId ?? null,
    thumbnailDerivativeId: instance.thumbnailDerivativeId ?? null,
    processingStatus: instance.processingStatus ?? study.processing_status,
    classification: instance.classification ?? null,
    frameManifest: instance.frameManifest ?? null,
  };
}

/** Dataset de um estudo específico (fallback quando não há série com imagem). */
export function studyDatasetById(
  groups: StudyWithSeries[],
  studyId: string | null | undefined,
  deviceName?: string | null
): ViewportDataset | null {
  if (!studyId) return null;
  const group = groups.find((g) => g.study.id === studyId);
  if (!group) return null;
  return studyToDataset(group, { deviceName });
}

/**
 * Estado de carga do viewer. Honesto (§17/§23):
 *   • PROCESSING/RECEIVED/STORED → PROCESSING (aguardando o worker)
 *   • FAILED → ERROR ; UNSUPPORTED → UNSUPPORTED ("visualização não suportada")
 *   • sem derivado renderizável nem URL → UNSUPPORTED (nunca cai no original.dcm)
 */
export function studyLoadState(group: StudyWithSeries | null | undefined): ViewerLoadState {
  if (!group) return "EMPTY";
  const { study } = group;

  const processing =
    study.processing_status ??
    group.series.flatMap((s) => s.instances).map((i) => i.processingStatus).find(Boolean);

  if (processing === "PROCESSING" || processing === "RECEIVED" || processing === "STORED") {
    return "PROCESSING";
  }
  if (processing === "FAILED") return "ERROR";
  if (processing === "UNSUPPORTED") return "UNSUPPORTED";

  // Vocabulário legado (Imaging Core)
  if (study.status === "processing" || study.status === "matching" || study.status === "received") {
    return "PROCESSING";
  }
  if (study.status === "error") return "ERROR";

  const hasInstances = group.series.some((s) => s.instances.length > 0);
  if (!hasInstances) return "EMPTY";

  const dataset = studyToDataset(group);
  if (!dataset) return "EMPTY";
  if (dataset.url || dataset.previewDerivativeId) return "READY";
  return "UNSUPPORTED";
}

/** Mapeia o status do estudo para o ProcessingStatus documentado. */
export function processingStatusFromStudy(study: ImagingStudy): ProcessingStatus {
  switch (study.status) {
    case "received":
      return "RECEIVED";
    case "processing":
    case "matching":
      return "PROCESSING";
    case "ready":
    case "matched":
      return "READY";
    case "error":
      return "FAILED";
    case "archived":
      return "UNSUPPORTED";
    default:
      return "STORED";
  }
}

/** Datasets para o modo Compare (2–4 estudos), preservando a ordem de seleção. */
export function buildCompareDatasets(
  studyIds: string[],
  groups: StudyWithSeries[],
  deviceNameById: (id: string | null, studyId: string) => string
): ViewportDataset[] {
  const byId = new Map(groups.map((g) => [g.study.id, g]));
  return studyIds
    .map((id) => {
      const group = byId.get(id);
      if (!group) return null;
      return studyToDataset(group, { deviceName: deviceNameById(group.study.device_id, group.study.id) });
    })
    .filter((d): d is ViewportDataset => Boolean(d));
}

/**
 * Constrói o dataset a partir de um alvo específico (estudo → série → instância).
 * Usado quando o usuário clica em uma instância no Series Browser.
 */
export function datasetFromTarget(
  groups: StudyWithSeries[],
  target: { studyId: string; seriesId: string | null; instanceId: string | null },
  deviceNameById: (id: string | null, studyId: string) => string
): ViewportDataset | null {
  const group = groups.find((g) => g.study.id === target.studyId);
  if (!group) return null;

  const series =
    group.series.find((s) => s.series.id === target.seriesId) ??
    group.series.find((s) => s.instances.length > 0) ??
    group.series[0];
  if (!series) return null;

  const instance =
    (target.instanceId ? series.instances.find((i) => i.id === target.instanceId) : undefined) ??
    series.instances[0];
  if (!instance) return null;

  const url = instance.previewUrl ?? instance.thumbnailUrl ?? instance.originalUrl ?? null;

  return {
    studyId: group.study.id,
    seriesId: series.series.id,
    instanceId: instance.instanceId ?? instance.id,
    modality: normalizeModality(series.series.modality ?? group.study.modality),
    laterality: parseLaterality(series.series.laterality),
    performedAt: group.study.study_date ?? group.study.received_at,
    deviceName: deviceNameById(group.study.device_id, group.study.id),
    url,
    originalUrl: instance.originalUrl ?? null,
    frameCount: instance.numberOfFrames ?? null,
    instanceNumber: instance.instanceNumber ?? null,
    previewDerivativeId: instance.previewDerivativeId ?? null,
    thumbnailDerivativeId: instance.thumbnailDerivativeId ?? null,
    processingStatus: instance.processingStatus ?? group.study.processing_status,
    classification: instance.classification ?? null,
    frameManifest: instance.frameManifest ?? null,
  };
}

/**
 * Resolve um par OD/OS dentro do mesmo conceito clínico (modalidade),
 * a partir dos estudos reais do paciente. NÃO infere lateralidade.
 */
export function resolveOdOsPair(
  groups: StudyWithSeries[],
  modality: ClinicalModality | null,
  deviceNameById: (id: string | null) => string
): { od: ViewportDataset | null; os: ViewportDataset | null } {
  const candidates = groups.filter((g) => {
    if (!modality) return true;
    const studyModality = normalizeModality(g.study.modality);
    return studyModality === modality;
  });

  let od: ViewportDataset | null = null;
  let os: ViewportDataset | null = null;

  candidates.forEach((g) => {
    const side = parseLaterality(
      g.series.find((s) => s.series.laterality)?.series.laterality ?? null
    );
    if (side === "OD" && !od) od = studyToDataset(g, { deviceName: deviceNameById(g.study.device_id) });
    if (side === "OS" && !os) os = studyToDataset(g, { deviceName: deviceNameById(g.study.device_id) });
  });

  return { od, os };
}