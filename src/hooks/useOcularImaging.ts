import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { CLINICAL_MODALITY_ORDER } from "@/lib/imagingModalities";
import {
  mapApiInstanceSummary,
  mapApiSeriesSummary,
  mapStudyDetailToStudy,
  mapTimelineItemToEntry,
  mapTimelineItemToStudy,
} from "@/lib/ocularViewerMappers";
import {
  isAbortError,
  isOcularApiError,
  ocularApiErrorMessage,
  ocularGatewayConfigured,
} from "@/services/ocularApi.client";
import {
  getPatientTimeline,
  getStudy,
  listSeriesInstances,
  listStudySeries,
} from "@/services/ocularViewerApi.service";
import type { ApiTimelineResponse } from "@/types/viewerApi";
import type {
  ClinicalModality,
  ImagingSeries,
  ImagingStudy,
  ImagingTimeline,
  ImagingTimelineEntry,
  ImagingWorkspaceSource,
  StudyWithSeries,
  ViewerImage,
} from "@/types/imaging";

/** §8/§24 — estados que ainda aguardam o Processing Worker. */
function isPendingStatus(status: string | null | undefined): boolean {
  return status === "RECEIVED" || status === "STORED" || status === "PROCESSING";
}

/** Ordena por data/hora decrescente (mais recente primeiro). */
function sortEntries(list: ImagingTimelineEntry[]): ImagingTimelineEntry[] {
  return [...list].sort((a, b) => (a.occurredAt < b.occurredAt ? 1 : a.occurredAt > b.occurredAt ? -1 : 0));
}

/** Append (paginação): mantém os itens já carregados e ignora ids repetidos. */
function appendEntries(prev: ImagingTimelineEntry[], incoming: ImagingTimelineEntry[]): ImagingTimelineEntry[] {
  const map = new Map<string, ImagingTimelineEntry>();
  prev.forEach((e) => map.set(e.id, e));
  incoming.forEach((e) => {
    if (!map.has(e.id)) map.set(e.id, e);
  });
  return Array.from(map.values());
}

/**
 * Refresh (polling): a primeira página recém-buscada é AUTORIDADE.
 * O item novo vence o antigo (corrige status/derivative ids obsoletos),
 * e as páginas mais antigas já carregadas são preservadas.
 */
function refreshEntries(prev: ImagingTimelineEntry[], incoming: ImagingTimelineEntry[]): ImagingTimelineEntry[] {
  const incomingIds = new Set(incoming.map((e) => e.id));
  const preserved = prev.filter((e) => !incomingIds.has(e.id));
  return [...incoming, ...preserved];
}

const EMPTY_TIMELINE: ImagingTimeline = { entries: [], modalities: [], dates: [] };

/**
 * Fonte de dados do workspace servida pelo OCULAR Viewer API (Python).
 *
 * Sprint 04E-C:
 *  • §8/§9/§11 — quando um estudo transiciona de PROCESSING → READY (via polling),
 *    os recursos JÁ carregados (Study/Series/Instances) são REVALIDATOS, para que
 *    `thumbnail_derivative_id`/`preview_derivative_id` apareçam sem reload de página.
 *  • §11 — request identity (generation guard) garante que uma resposta atrasada de
 *    Study A não sobrescreva a seleção atual (Study B).
 *  • §12 — paginação por cursor.
 *  • §14 — lazy loading de séries/instâncias.
 *  • §24 — polling moderado apenas enquanto houver itens aguardando processamento.
 */
export function useOcularImaging(patientId?: string): ImagingWorkspaceSource {
  const configured = ocularGatewayConfigured();

  const [entries, setEntries] = useState<ImagingTimelineEntry[]>([]);
  const [studiesById, setStudiesById] = useState<Record<string, ImagingStudy>>({});
  const [seriesByStudy, setSeriesByStudy] = useState<Record<string, ImagingSeries[]>>({});
  const [instancesBySeries, setInstancesBySeries] = useState<Record<string, ViewerImage[]>>({});
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [errorStatus, setErrorStatus] = useState<number | null>(null);
  const [seriesLoading, setSeriesLoading] = useState<Record<string, boolean>>({});
  const [instancesLoading, setInstancesLoading] = useState<Record<string, boolean>>({});
  const [nonce, setNonce] = useState(0);

  const reload = useCallback(() => setNonce((n) => n + 1), []);

  const patientIdRef = useRef(patientId);
  useEffect(() => {
    patientIdRef.current = patientId;
  }, [patientId]);

  const loadedSeriesRef = useRef<Set<string>>(new Set());
  const inFlightSeriesRef = useRef<Set<string>>(new Set());
  const loadedInstancesRef = useRef<Set<string>>(new Set());
  const inFlightInstancesRef = useRef<Set<string>>(new Set());
  // §11 — request identity por chave (Study/Series)
  const studyReqGen = useRef<Map<string, number>>(new Map());
  const seriesReqGen = useRef<Map<string, number>>(new Map());
  // Espelhos síncronos do estado (para revalidação sem depender de render)
  const seriesByStudyRef = useRef<Record<string, ImagingSeries[]>>({});
  const instancesBySeriesRef = useRef<Record<string, ViewerImage[]>>({});
  // §9 — último ProcessingStatus conhecido por estudo (detecção de transição)
  const statusByStudyRef = useRef<Map<string, string>>(new Map());

  const resetPatientState = useCallback(() => {
    setEntries([]);
    setStudiesById({});
    setSeriesByStudy({});
    setInstancesBySeries({});
    setNextCursor(null);
    setError(null);
    setErrorStatus(null);
    seriesByStudyRef.current = {};
    instancesBySeriesRef.current = {};
    loadedSeriesRef.current.clear();
    inFlightSeriesRef.current.clear();
    loadedInstancesRef.current.clear();
    inFlightInstancesRef.current.clear();
    studyReqGen.current.clear();
    seriesReqGen.current.clear();
    statusByStudyRef.current.clear();
  }, []);

  // ── Fetch Study + Series (com request identity §11) ─────────
  const fetchStudyAndSeries = useCallback(
    (studyId: string, opts: { force?: boolean } = {}) => {
      if (!configured || !studyId) return;
      if (!opts.force && (loadedSeriesRef.current.has(studyId) || inFlightSeriesRef.current.has(studyId))) {
        return;
      }
      const gen = (studyReqGen.current.get(studyId) ?? 0) + 1;
      studyReqGen.current.set(studyId, gen);
      inFlightSeriesRef.current.add(studyId);
      const pid = patientIdRef.current;
      setSeriesLoading((s) => ({ ...s, [studyId]: true }));

      Promise.all([getStudy(studyId), listStudySeries(studyId)])
        .then(([detail, page]) => {
          // §11 — descarta resposta obsoleta (outro paciente ou request mais nova)
          if (patientIdRef.current !== pid || studyReqGen.current.get(studyId) !== gen) return;
          const detailMapped = mapStudyDetailToStudy(detail);
          setStudiesById((prev) => {
            const existing = prev[studyId];
            const nextStudy = (existing ? { ...existing, ...detailMapped } : { ...detailMapped }) as ImagingStudy;
            return { ...prev, [studyId]: nextStudy };
          });
          setSeriesByStudy((prev) => {
            const next = { ...prev, [studyId]: page.items.map(mapApiSeriesSummary) };
            seriesByStudyRef.current = next;
            return next;
          });
          loadedSeriesRef.current.add(studyId);
        })
        .catch(() => {
          // silencioso: o browser mostra estado vazio/erro apropriado
        })
        .finally(() => {
          inFlightSeriesRef.current.delete(studyId);
          setSeriesLoading((s) => ({ ...s, [studyId]: false }));
        });
    },
    [configured]
  );

  // ── Fetch Instances (com request identity §11) ──────────────
  const fetchInstances = useCallback(
    (seriesId: string, opts: { force?: boolean } = {}) => {
      if (!configured || !seriesId) return;
      if (!opts.force && (loadedInstancesRef.current.has(seriesId) || inFlightInstancesRef.current.has(seriesId))) {
        return;
      }
      const gen = (seriesReqGen.current.get(seriesId) ?? 0) + 1;
      seriesReqGen.current.set(seriesId, gen);
      inFlightInstancesRef.current.add(seriesId);
      const pid = patientIdRef.current;
      setInstancesLoading((s) => ({ ...s, [seriesId]: true }));

      listSeriesInstances(seriesId)
        .then((page) => {
          if (patientIdRef.current !== pid || seriesReqGen.current.get(seriesId) !== gen) return;
          setInstancesBySeries((prev) => {
            const next = { ...prev, [seriesId]: page.items.map((i) => mapApiInstanceSummary(i)) };
            instancesBySeriesRef.current = next;
            return next;
          });
          loadedInstancesRef.current.add(seriesId);
        })
        .catch(() => {})
        .finally(() => {
          inFlightInstancesRef.current.delete(seriesId);
          setInstancesLoading((s) => ({ ...s, [seriesId]: false }));
        });
    },
    [configured]
  );

  /**
   * §9 — Revalida um estudo selecionado/carregado: re-lê Study + Series e re-lê as
   * instâncias de séries já carregadas, para pegar derivative ids que só existem
   * depois do PROCESSING → READY. NÃO recarrega a página inteira.
   */
  const revalidateStudy = useCallback(
    (studyId: string) => {
      // Só revalida o que já está sendo exibido; o resto carrega fresco ao ser selecionado.
      if (!loadedSeriesRef.current.has(studyId)) return;
      fetchStudyAndSeries(studyId, { force: true });
      const seriesList = seriesByStudyRef.current[studyId] ?? [];
      seriesList.forEach((s) => {
        if (loadedInstancesRef.current.has(s.id)) fetchInstances(s.id, { force: true });
      });
    },
    [fetchStudyAndSeries, fetchInstances]
  );

  // ── Aplicação de página da timeline ─────────────────────────
  const applyPage = useCallback(
    (res: ApiTimelineResponse, mode: "replace" | "append" | "refresh") => {
      const pid = patientIdRef.current ?? "";
      const mapped = res.items
        .map((item) => mapTimelineItemToEntry(item, pid))
        .filter((e): e is ImagingTimelineEntry => Boolean(e));

      setEntries((prev) => {
        if (mode === "replace") return sortEntries(mapped);
        if (mode === "append") return sortEntries(appendEntries(prev, mapped));
        return sortEntries(refreshEntries(prev, mapped));
      });

      setStudiesById((prev) => {
        const next = { ...prev };
        res.items.forEach((item) => {
          const existing = next[item.study_id];
          const base = mapTimelineItemToStudy(item, pid);
          next[item.study_id] = existing ? { ...existing, ...base } : base;
        });
        return next;
      });

      setNextCursor(res.next_cursor ?? null);

      // §8/§9 — detecta transições PROCESSING → estado terminal e revalida o que está aberto.
      const toRevalidate: string[] = [];
      res.items.forEach((item) => {
        const prevStatus = statusByStudyRef.current.get(item.study_id);
        const now = item.processing_status;
        if (prevStatus && isPendingStatus(prevStatus) && !isPendingStatus(now)) {
          toRevalidate.push(item.study_id);
        }
        statusByStudyRef.current.set(item.study_id, now);
      });
      toRevalidate.forEach((id) => revalidateStudy(id));
    },
    [revalidateStudy]
  );

  // Carregamento inicial (com cancellation).
  useEffect(() => {
    if (!configured || !patientId) {
      resetPatientState();
      setLoading(false);
      return undefined;
    }

    const controller = new AbortController();
    resetPatientState();
    setLoading(true);

    getPatientTimeline(patientId, {}, { signal: controller.signal })
      .then((res) => {
        if (controller.signal.aborted) return;
        applyPage(res, "replace");
      })
      .catch((err) => {
        if (isAbortError(err) || controller.signal.aborted) return;
        setError(ocularApiErrorMessage(err, "Não foi possível carregar a timeline."));
        setErrorStatus(isOcularApiError(err) ? err.status : null);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [configured, patientId, nonce, applyPage, resetPatientState]);

  const loadMoreTimeline = useCallback(() => {
    if (!configured || !patientId || !nextCursor || loadingMore) return;
    setLoadingMore(true);
    getPatientTimeline(patientId, { cursor: nextCursor })
      .then((res) => applyPage(res, "append"))
      .catch((err) => {
        if (!isAbortError(err)) {
          setError(ocularApiErrorMessage(err));
          setErrorStatus(isOcularApiError(err) ? err.status : null);
        }
      })
      .finally(() => setLoadingMore(false));
  }, [configured, patientId, nextCursor, loadingMore, applyPage]);

  // §24 — Polling moderado APENAS enquanto houver itens aguardando processamento.
  // §9 — cada tick usa "refresh" (a primeira página é autoridade) e dispara revalidação
  // dos recursos selecionados quando algum estudo vira READY/WARNING/FAILED/UNSUPPORTED.
  const hasPending = entries.some((e) => isPendingStatus(e.processingStatus));

  useEffect(() => {
    if (!configured || !patientId || !hasPending) return undefined;
    const timer = window.setInterval(() => {
      getPatientTimeline(patientId, {})
        .then((res) => applyPage(res, "refresh"))
        .catch(() => {});
    }, 15000);
    return () => window.clearInterval(timer);
  }, [configured, patientId, hasPending, applyPage]);

  const groups: StudyWithSeries[] = useMemo(
    () =>
      entries
        .map((entry) => {
          const studyId = entry.studyIds[0];
          const study = studyId ? studiesById[studyId] : undefined;
          if (!study) return null;
          const series = (seriesByStudy[studyId] ?? []).map((s) => ({
            series: s,
            instances: instancesBySeries[s.id] ?? [],
          }));
          return { study, series } as StudyWithSeries;
        })
        .filter((g): g is StudyWithSeries => Boolean(g)),
    [entries, studiesById, seriesByStudy, instancesBySeries]
  );

  const timeline: ImagingTimeline = useMemo(() => {
    if (entries.length === 0) {
      return { ...EMPTY_TIMELINE, nextCursor, hasMore: Boolean(nextCursor), source: "python" };
    }
    const modalitiesSet = new Set<ClinicalModality>();
    entries.forEach((e) => {
      if (e.modality) modalitiesSet.add(e.modality);
    });
    const modalities = CLINICAL_MODALITY_ORDER.filter((m) => modalitiesSet.has(m));
    const dates = Array.from(new Set(entries.map((e) => e.date))).sort((a, b) => (a < b ? 1 : -1));
    return {
      entries,
      modalities,
      dates,
      nextCursor,
      hasMore: Boolean(nextCursor),
      source: "python",
    };
  }, [entries, nextCursor]);

  return {
    groups,
    legacy: [],
    timeline,
    loading,
    error,
    errorStatus,
    reload,
    source: "python",
    configured,
    hasMoreTimeline: Boolean(nextCursor),
    loadMoreTimeline,
    loadingMoreTimeline: loadingMore,
    loadSeries: fetchStudyAndSeries,
    loadInstances: fetchInstances,
    seriesLoading,
    instancesLoading,
  };
}