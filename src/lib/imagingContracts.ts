import type {
  AIAnalysisRequest,
  ImagingSeries,
  ImagingStudy,
  RetiSyncContext,
  ViewerImage,
} from "@/types/imaging";

/**
 * Contratos de integração futura (RetiSync / Ocular AI).
 * NÃO executam análise nem chamam serviços externos — apenas montam o payload
 * padronizado a partir de IDs reais do Imaging Core.
 */

export function buildRetiSyncContext(input: {
  patientId?: string | null;
  examId?: string | null;
  study?: Pick<ImagingStudy, "id" | "modality" | "study_date"> | null;
  series?: Pick<ImagingSeries, "id" | "laterality"> | null;
  instanceId?: string | null;
  performedAt?: string | null;
}): RetiSyncContext {
  return {
    patientId: input.patientId ?? null,
    examId: input.examId ?? null,
    studyId: input.study?.id ?? null,
    seriesId: input.series?.id ?? null,
    instanceId: input.instanceId ?? null,
    modality: input.study?.modality ?? null,
    laterality: input.series?.laterality ?? null,
    performedAt: input.performedAt ?? input.study?.study_date ?? null,
  };
}

export function buildRetiSyncQuery(context: RetiSyncContext): string {
  const params = new URLSearchParams();
  Object.entries(context).forEach(([key, value]) => {
    if (value) params.set(key, String(value));
  });
  return params.toString();
}

export function buildAIAnalysisRequest(input: {
  organizationId: string;
  patientId?: string | null;
  examId?: string | null;
  studyId?: string | null;
  seriesId?: string | null;
  instances?: Pick<ViewerImage, "instanceId">[];
  modality?: string | null;
  laterality?: string | null;
}): AIAnalysisRequest {
  return {
    organizationId: input.organizationId,
    patientId: input.patientId ?? null,
    examId: input.examId ?? null,
    studyId: input.studyId ?? null,
    seriesId: input.seriesId ?? null,
    instanceIds: (input.instances ?? [])
      .map((i) => i.instanceId)
      .filter((id): id is string => Boolean(id)),
    modality: input.modality ?? null,
    laterality: input.laterality ?? null,
  };
}

/** Payload conceitual que o futuro Ocular Gateway enviará ao Imaging Core. */
export interface IngestionStudyPayload {
  source: "dicom" | "dicomweb" | "connector" | "api" | "upload" | "manual";
  studyInstanceUID?: string;
  accessionNumber?: string;
  modality?: string;
  studyDate?: string;
  studyDescription?: string;
  device?: {
    manufacturer?: string;
    model?: string;
    serialNumber?: string;
    stationName?: string;
  };
  patient?: {
    id?: string;
    name?: string;
    birthDate?: string;
    sex?: string;
  };
  metadata?: Record<string, unknown>;
}

export function buildIngestionPayloadExample(): IngestionStudyPayload {
  return {
    source: "dicom",
    studyInstanceUID: "1.2.826.0.1.3680043.8.498.000000",
    accessionNumber: "ACC-2026-00001",
    modality: "OCT",
    studyDate: new Date().toISOString(),
    device: { manufacturer: "ZEISS", model: "CIRRUS 6000", stationName: "OCT-1" },
    patient: { id: "OC-000184", name: "NOME PACIENTE", birthDate: "1958-04-12", sex: "F" },
  };
}