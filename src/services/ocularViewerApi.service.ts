// ─────────────────────────────────────────────────────────────
// OCULAR VIEWER API SERVICE
// Wrappers tipados dos endpoints do contrato (v1, Sprint 04E-A).
// A UI NUNCA chama o Gateway diretamente — tudo passa por aqui.
//
// Endpoints (exatamente os do contrato):
//   GET /api/v1/imaging/patients/{patient_id}/summary    (nome, MRN, nascimento, sexo)
//   GET /api/v1/imaging/patients/{patient_id}/timeline   (cursor, limit ≤ 200)
//   GET /api/v1/imaging/studies/{study_id}
//   GET /api/v1/imaging/studies/{study_id}/series        (cursor, padrão 100)
//   GET /api/v1/imaging/series/{series_id}/instances     (cursor, padrão 100)
//   GET /api/v1/imaging/instances/{instance_id}
//   GET /api/v1/imaging/instances/{instance_id}/derivatives
//   GET /api/v1/imaging/derivatives/{derivative_id}/access
// ─────────────────────────────────────────────────────────────

import { ocularRequest } from "@/services/ocularApi.client";
import type {
  ApiDerivativeAccess,
  ApiInstanceDerivativesResponse,
  ApiInstanceDetail,
  ApiInstanceSummary,
  ApiPage,
  ApiPatientSummary,
  ApiSeriesSummary,
  ApiStudyDetail,
  ApiTimelineResponse,
} from "@/types/viewerApi";

/** Defaults do contrato. */
export const VIEWER_TIMELINE_PAGE_SIZE = 50;
export const VIEWER_SERIES_PAGE_SIZE = 100;
export const VIEWER_INSTANCE_PAGE_SIZE = 100;

export interface ApiAbortOptions {
  signal?: AbortSignal;
}

// §4 — Timeline longitudinal (paginada por cursor)
export interface TimelineQuery {
  limit?: number;
  cursor?: string | null;
  dateFrom?: string | null;
  dateTo?: string | null;
  modality?: string | null;
  laterality?: string | null;
  device?: string | null;
  status?: string | null;
}

export function getPatientTimeline(
  patientId: string,
  query: TimelineQuery = {},
  opts: ApiAbortOptions = {}
): Promise<ApiTimelineResponse> {
  return ocularRequest<ApiTimelineResponse>(
    `/imaging/patients/${encodeURIComponent(patientId)}/timeline`,
    {
      query: {
        limit: query.limit ?? VIEWER_TIMELINE_PAGE_SIZE,
        cursor: query.cursor ?? undefined,
        date_from: query.dateFrom ?? undefined,
        date_to: query.dateTo ?? undefined,
        modality: query.modality ?? undefined,
        laterality: query.laterality ?? undefined,
        device: query.device ?? undefined,
        status: query.status ?? undefined,
      },
      signal: opts.signal,
    }
  );
}

// Patient summary — existência + acesso + identificação do paciente para o Imaging
// Workspace. O Gateway é a autoridade: paciente de outra organização = 404.
export function getImagingPatientSummary(
  patientId: string,
  opts: ApiAbortOptions = {}
): Promise<ApiPatientSummary> {
  return ocularRequest<ApiPatientSummary>(
    `/imaging/patients/${encodeURIComponent(patientId)}/summary`,
    { signal: opts.signal }
  );
}

// §4 — Study
export function getStudy(studyId: string, opts: ApiAbortOptions = {}): Promise<ApiStudyDetail> {
  return ocularRequest<ApiStudyDetail>(`/imaging/studies/${encodeURIComponent(studyId)}`, {
    signal: opts.signal,
  });
}

export function listStudySeries(
  studyId: string,
  query: { limit?: number; cursor?: string | null } = {},
  opts: ApiAbortOptions = {}
): Promise<ApiPage<ApiSeriesSummary>> {
  return ocularRequest<ApiPage<ApiSeriesSummary>>(
    `/imaging/studies/${encodeURIComponent(studyId)}/series`,
    {
      query: {
        limit: query.limit ?? VIEWER_SERIES_PAGE_SIZE,
        cursor: query.cursor ?? undefined,
      },
      signal: opts.signal,
    }
  );
}

// §4 — Instances
export function listSeriesInstances(
  seriesId: string,
  query: { limit?: number; cursor?: string | null } = {},
  opts: ApiAbortOptions = {}
): Promise<ApiPage<ApiInstanceSummary>> {
  return ocularRequest<ApiPage<ApiInstanceSummary>>(
    `/imaging/series/${encodeURIComponent(seriesId)}/instances`,
    {
      query: {
        limit: query.limit ?? VIEWER_INSTANCE_PAGE_SIZE,
        cursor: query.cursor ?? undefined,
      },
      signal: opts.signal,
    }
  );
}

export function getInstance(
  instanceId: string,
  opts: ApiAbortOptions = {}
): Promise<ApiInstanceDetail> {
  return ocularRequest<ApiInstanceDetail>(
    `/imaging/instances/${encodeURIComponent(instanceId)}`,
    { signal: opts.signal }
  );
}

/**
 * §4/§5 (04E-C) — todas as versões de derivatives de uma instância.
 * Resposta REAL do backend:
 *   { "instance_id": "<uuid>", "items": [ <DerivativeSummary>... ] }
 * NÃO é paginado (não há `next_cursor` nem `limit`).
 */
export function listInstanceDerivatives(
  instanceId: string,
  opts: ApiAbortOptions = {}
): Promise<ApiInstanceDerivativesResponse> {
  return ocularRequest<ApiInstanceDerivativesResponse>(
    `/imaging/instances/${encodeURIComponent(instanceId)}/derivatives`,
    { signal: opts.signal }
  );
}

// §4/§18 — Access: URL assinada temporária (TTL ~300s; nunca persistir).
export function getDerivativeAccess(
  derivativeId: string,
  opts: ApiAbortOptions = {}
): Promise<ApiDerivativeAccess> {
  return ocularRequest<ApiDerivativeAccess>(
    `/imaging/derivatives/${encodeURIComponent(derivativeId)}/access`,
    { signal: opts.signal }
  );
}