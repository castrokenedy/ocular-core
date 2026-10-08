import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { usePatient } from "@/hooks/usePatient";
import { usePatientExams } from "@/hooks/usePatientExams";
import { useImagingSource } from "@/hooks/useImagingSource";
import { useImagingPatientSummary } from "@/hooks/useImagingPatientSummary";
import { ocularGatewayConfigured } from "@/services/ocularApi.client";
import { useDevices, deviceDisplayName } from "@/hooks/useDevices";
import { formatDatePtBr } from "@/lib/clinicalIds";
import { modalityMeta, normalizeModality, parseLaterality } from "@/lib/imagingModalities";
import { DEFAULT_TIMELINE_FILTERS, type ViewerTimelineFilters } from "@/lib/imagingTimeline";
import {
  buildCompareDatasets,
  datasetFromTarget,
  studyDatasetById,
  studyLoadState,
  studyToDataset,
  MAX_COMPARE,
} from "@/services/viewer.service";
import type {
  ClinicalModality,
  ImagingStudy,
  RetiSyncMode,
  ViewportDataset,
  ViewportLayout,
  ViewportSyncAxis,
  ViewportSyncState,
} from "@/types/imaging";
import ImagingWorkspaceHeader from "./components/ImagingWorkspaceHeader";
import ClinicalWorkspacesSidebar from "./components/ClinicalWorkspacesSidebar";
import LongitudinalTimelinePanel from "./components/LongitudinalTimelinePanel";
import StudySeriesBrowser from "./components/StudySeriesBrowser";
import ViewerShell from "./components/ViewerShell";
import CompareWorkspace from "./components/CompareWorkspace";

type TimelineView = "matrix" | "year";
interface ViewerTarget {
  studyId: string;
  seriesId: string | null;
  instanceId: string | null;
}

/**
 * Tela de estado de acesso/erro para a rota Gateway-autoritativa. O texto nunca
 * expõe detalhe técnico (status HTTP/código interno) — só a categoria ao usuário.
 */
function AccessStatusScreen({
  icon,
  message,
  actionLabel,
  actionTo,
  onRetry,
}: {
  icon: string;
  message: string;
  actionLabel: string;
  actionTo?: string;
  onRetry?: () => void;
}) {
  return (
    <div className="mx-auto flex max-w-[1400px] flex-col items-center justify-center gap-3 py-24 text-center">
      <i className={`${icon} text-4xl text-foreground-300`} />
      <p className="text-sm text-foreground-600">{message}</p>
      {actionTo ? (
        <Link to={actionTo} className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600">
          {actionLabel}
        </Link>
      ) : (
        <button
          type="button"
          onClick={onRetry}
          className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}

/** Tela por categoria de erro HTTP do Gateway — nunca "não encontrado" para 5xx/rede. */
function gatewayErrorScreen(status: number | null, onRetry: () => void) {
  switch (status) {
    case 401:
      return (
        <AccessStatusScreen
          icon="ri-lock-line"
          message="Sessão expirada. Faça login novamente."
          actionLabel="Ir para login"
          actionTo="/login"
        />
      );
    case 403:
      return (
        <AccessStatusScreen
          icon="ri-shield-cross-line"
          message="Você não tem permissão para acessar este paciente."
          actionLabel="Voltar para pacientes"
          actionTo="/patients"
        />
      );
    case 404:
      return (
        <AccessStatusScreen
          icon="ri-user-unfollow-line"
          message="Paciente ou recurso não encontrado."
          actionLabel="Voltar para pacientes"
          actionTo="/patients"
        />
      );
    default:
      return (
        <AccessStatusScreen
          icon="ri-error-warning-line"
          message="Não foi possível carregar os dados. Tente novamente."
          actionLabel="Tentar novamente"
          onRetry={onRetry}
        />
      );
  }
}

const LOADING_SKELETON = (
  <div className="mx-auto max-w-[1400px] space-y-4">
    <div className="h-14 animate-pulse rounded-lg bg-background-100" />
    <div className="h-[70vh] animate-pulse rounded-lg bg-background-100" />
  </div>
);

/** Chave de data local, tolerante a strings date-only ("YYYY-MM-DD"). */
function toDateKey(iso: string | null | undefined): string | null {
  if (!iso) return null;
  if (/^\d{4}-\d{2}-\d{2}$/.test(iso)) return iso;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function layoutForCount(count: number): ViewportLayout {
  if (count <= 1) return "1x1";
  if (count === 2) return "1x2";
  if (count === 3) return "3x1";
  return "2x2";
}

/**
 * OCULAR CLINICAL IMAGING WORKSPACE
 * Patient → Histórico longitudinal → Modalidades → Estudos → Séries → Imagens → Viewer → Compare.
 * Sprint 04E-B — dados servidos pelo Viewer API Python quando configurado
 * (fallback Readdy Backend). A UI não chama o banco/Gateway diretamente.
 */
export default function ImagingWorkspace() {
  const { id: patientId } = useParams<{ id: string }>();

  // Gateway configurado: o PostgreSQL OCULAR (via Gateway) é a ÚNICA fonte de
  // existência, acesso e identificação do paciente nesta rota. `usePatient`
  // (Supabase/Readdy) só roda no caminho legado, sem Gateway.
  const gatewayMode = ocularGatewayConfigured();
  const patientState = usePatient(gatewayMode ? undefined : patientId);
  const patientSummary = useImagingPatientSummary(patientId);
  // Exames (entidade clínica Exam) só existem no cadastro legado (Supabase): no modo
  // Gateway o contador é omitido — nunca derivado de estudos, nunca consultado no Supabase.
  const examsState = usePatientExams(gatewayMode ? undefined : patientId);
  const source = useImagingSource(patientId);
  const devicesState = useDevices();

  // ── Estado de UI ────────────────────────────────────────────
  const [activeWorkspace, setActiveWorkspace] = useState("imaging-viewer");
  const [timelineView, setTimelineView] = useState<TimelineView>("matrix");
  const [filters, setFilters] = useState<ViewerTimelineFilters>(DEFAULT_TIMELINE_FILTERS);
  const [selectedDate, setSelectedDate] = useState<string | null>(null);
  const [selectedModality, setSelectedModality] = useState<ClinicalModality | null>(null);
  const [selectedStudyId, setSelectedStudyId] = useState<string | null>(null);
  const [viewerTarget, setViewerTarget] = useState<ViewerTarget | null>(null);
  const [odosMode, setOdosMode] = useState(false);
  const [layout, setLayout] = useState<ViewportLayout>("1x1");
  const [activeTools, setActiveTools] = useState<string[]>(["pan"]);
  const [syncState, setSyncState] = useState<ViewportSyncState>({ enabled: false, axes: ["zoom", "pan"] });
  const [compareSelectMode, setCompareSelectMode] = useState(false);
  const [compareSelection, setCompareSelection] = useState<string[]>([]);
  const [compareMode, setCompareMode] = useState(false);
  const [retiSyncMode, setRetiSyncMode] = useState<RetiSyncMode>("side-by-side");

  // ── Dados reais ─────────────────────────────────────────────
  const groups = source.groups;
  const legacy = source.legacy;
  const devices = useMemo(() => devicesState.data ?? [], [devicesState.data]);

  const deviceName = useCallback(
    (id: string | null) => deviceDisplayName(devices.find((d) => d.id === id) ?? null),
    [devices]
  );

  /** Label do equipamento: no path Python vem de `devices[]`, não de device_id. */
  const deviceLabelFor = useCallback(
    (study: ImagingStudy): string => {
      if (study.source_api === "python") {
        const label = (study.devices ?? [])
          .map((d) => [d.manufacturer, d.model].filter(Boolean).join(" "))
          .filter(Boolean)
          .join(" / ");
        if (label) return label;
      }
      return deviceName(study.device_id);
    },
    [deviceName]
  );

  const deviceForStudy = useCallback(
    (_deviceId: string | null, studyId: string) => {
      const g = groups.find((x) => x.study.id === studyId);
      return g ? deviceLabelFor(g.study) : "—";
    },
    [groups, deviceLabelFor]
  );

  const deviceOptions = useMemo(
    () => devices.map((d) => ({ id: d.id, name: deviceDisplayName(d) })),
    [devices]
  );

  /** Estudos visíveis: todos, ou os que pertencem à célula selecionada. */
  const visibleGroups = useMemo(() => {
    if (!selectedDate || !selectedModality) return groups;
    return groups.filter((g) => {
      const dateKey = toDateKey(g.study.study_date ?? g.study.received_at);
      if (dateKey !== selectedDate) return false;
      const m = normalizeModality(g.study.modality) ?? normalizeModality(g.study.study_description);
      return m === selectedModality;
    });
  }, [groups, selectedDate, selectedModality]);

  // Seleção automática de estudo coerente com o filtro.
  useEffect(() => {
    if (visibleGroups.length === 0) {
      setSelectedStudyId(null);
      return;
    }
    if (!visibleGroups.some((g) => g.study.id === selectedStudyId)) {
      setSelectedStudyId(visibleGroups[0].study.id);
      setViewerTarget(null);
    }
  }, [visibleGroups, selectedStudyId]);

  const selectedGroup = useMemo(
    () => visibleGroups.find((g) => g.study.id === selectedStudyId) ?? visibleGroups[0] ?? null,
    [visibleGroups, selectedStudyId]
  );

  /** Par OD/OS a partir da lateralidade real do estudo (nunca inferida). */
  const odOsStudyIds = useMemo(() => {
    const candidates = groups.filter((g) => {
      if (!selectedModality) return true;
      return normalizeModality(g.study.modality) === selectedModality;
    });
    let od: string | null = null;
    let os: string | null = null;
    candidates.forEach((g) => {
      const side =
        g.study.laterality ??
        parseLaterality(g.series.find((s) => s.series.laterality)?.series.laterality ?? null);
      if (side === "OD" && !od) od = g.study.id;
      if (side === "OS" && !os) os = g.study.id;
    });
    return { od, os };
  }, [groups, selectedModality]);

  const canCompareOdOs = Boolean(odOsStudyIds.od && odOsStudyIds.os);

  const odos = useMemo(
    () => ({
      od: odOsStudyIds.od
        ? studyDatasetById(groups, odOsStudyIds.od, deviceForStudy(null, odOsStudyIds.od))
        : null,
      os: odOsStudyIds.os
        ? studyDatasetById(groups, odOsStudyIds.os, deviceForStudy(null, odOsStudyIds.os))
        : null,
    }),
    [groups, odOsStudyIds, deviceForStudy]
  );

  // Datasets exibidos no viewer normal.
  const normalDatasets = useMemo<ViewportDataset[]>(() => {
    if (odosMode) {
      return [odos.od, odos.os].filter((d): d is ViewportDataset => Boolean(d));
    }
    if (viewerTarget) {
      const ds = datasetFromTarget(groups, viewerTarget, deviceForStudy);
      if (ds) return [ds];
    }
    if (!selectedGroup) return [];
    const ds = studyToDataset(selectedGroup, { deviceName: deviceLabelFor(selectedGroup.study) });
    return ds ? [ds] : [];
  }, [odosMode, odos, viewerTarget, selectedGroup, groups, deviceForStudy, deviceLabelFor]);

  const browseLoadState = odosMode ? "READY" : studyLoadState(selectedGroup);

  const compareDatasets = useMemo(
    () => buildCompareDatasets(compareSelection, groups, deviceForStudy),
    [compareSelection, groups, deviceForStudy]
  );

  const imageCount = useMemo(() => {
    if (source.source === "python") {
      return source.timeline.entries.reduce((acc, e) => acc + (e.instanceCount ?? 0), 0);
    }
    return groups.reduce((acc, g) => acc + g.series.reduce((a, s) => a + s.instances.length, 0), 0) + legacy.length;
  }, [source.source, source.timeline.entries, groups, legacy]);

  const studyCount = useMemo(() => {
    if (source.source === "python") {
      return new Set(source.timeline.entries.flatMap((e) => e.studyIds)).size;
    }
    return groups.length;
  }, [source.source, source.timeline.entries, groups]);

  const contextLabel = useMemo(() => {
    if (odosMode) return "OD × OS — comparação de lateralidade";
    const group = selectedGroup?.study;
    if (!group) return undefined;
    const meta = modalityMeta(normalizeModality(group.modality) ?? normalizeModality(group.study_description));
    return `${meta.label} · ${group.study_date ? formatDatePtBr(group.study_date) : "data não informada"}`;
  }, [odosMode, selectedGroup]);

  // ── Lazy loading (Viewer API): séries/instâncias só do que precisa renderizar ──
  const neededStudyIds = useMemo(() => {
    const ids = new Set<string>();
    if (odosMode) {
      if (odOsStudyIds.od) ids.add(odOsStudyIds.od);
      if (odOsStudyIds.os) ids.add(odOsStudyIds.os);
    } else if (viewerTarget) {
      ids.add(viewerTarget.studyId);
    } else if (selectedStudyId) {
      ids.add(selectedStudyId);
    }
    if (compareMode) compareSelection.forEach((id) => ids.add(id));
    return Array.from(ids);
  }, [odosMode, odOsStudyIds, viewerTarget, selectedStudyId, compareMode, compareSelection]);

  const { loadSeries, loadInstances } = source;

  useEffect(() => {
    if (source.source !== "python") return;
    neededStudyIds.forEach((id) => loadSeries(id));
  }, [source.source, loadSeries, neededStudyIds]);

  useEffect(() => {
    if (source.source !== "python") return;
    neededStudyIds.forEach((sid) => {
      const g = groups.find((x) => x.study.id === sid);
      const first = g?.series[0];
      if (first) loadInstances(first.series.id);
    });
  }, [source.source, loadInstances, groups, neededStudyIds]);

  // ── Handlers ────────────────────────────────────────────────
  function handleWorkspaceSelect(key: string) {
    setActiveWorkspace(key);
    if (key === "compare") {
      setCompareSelectMode(true);
      setTimelineView("matrix");
    } else {
      setCompareSelectMode(false);
    }
  }

  function handleSelectCell(date: string, modality: ClinicalModality) {
    setSelectedDate((prev) => (prev === date && selectedModality === modality ? null : date));
    setSelectedModality(modality);
    setOdosMode(false);
    setViewerTarget(null);
  }

  function toggleCompareStudies(studyIds: string[]) {
    if (studyIds.length === 0) return;
    setCompareSelection((prev) => {
      const allSelected = studyIds.every((id) => prev.includes(id));
      if (allSelected) return prev.filter((id) => !studyIds.includes(id));
      const next = [...prev];
      studyIds.forEach((id) => {
        if (!next.includes(id) && next.length < MAX_COMPARE) next.push(id);
      });
      return next;
    });
  }

  function clearCompare() {
    setCompareSelection([]);
  }

  function openCompare() {
    if (compareSelection.length < 2) return;
    setLayout(layoutForCount(compareSelection.length));
    setCompareMode(true);
  }

  function handleOpenInViewer(studyId: string, seriesId: string, instanceId: string | null) {
    setSelectedStudyId(studyId);
    setViewerTarget({ studyId, seriesId, instanceId });
    setOdosMode(false);
    setLayout("1x1");
  }

  function handleCompareOdOs() {
    if (!canCompareOdOs) return;
    setOdosMode(true);
    setLayout("1x2");
  }

  function refreshAll() {
    if (gatewayMode) patientSummary.reload();
    else patientState.reload();
    if (!gatewayMode) examsState.reload();
    source.reload();
  }

  const refreshing =
    (gatewayMode ? patientSummary.status === "loading" : patientState.loading) || source.loading;
  const sourceLabel = source.source === "python" ? "Viewer API" : "Readdy Backend";

  // ── Estados de página ───────────────────────────────────────
  if (!patientId) {
    return (
      <div className="mx-auto flex max-w-[1400px] flex-col items-center justify-center gap-3 py-24 text-center">
        <i className="ri-focus-3-line text-4xl text-foreground-300" />
        <p className="text-sm text-foreground-600">Paciente inválido.</p>
        <Link to="/patients" className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600">
          Ir para pacientes
        </Link>
      </div>
    );
  }

  // OCULAR Gateway é a autoridade desta rota: GET /patients/{id}/summary decide
  // existência + acesso (membership, role, tenant) e fornece nome/MRN/nascimento/
  // sexo. O Supabase/Readdy não participa. Enquanto o summary carrega, só skeleton
  // (nunca um falso "não encontrado"); 5xx/rede viram erro de carregamento.
  let patient;
  if (gatewayMode) {
    if (patientSummary.status === "idle" || patientSummary.status === "loading") {
      return LOADING_SKELETON;
    }
    if (patientSummary.status === "error" || !patientSummary.data) {
      return gatewayErrorScreen(patientSummary.errorStatus, patientSummary.reload);
    }
    const hasTimelineData = source.groups.length > 0 || source.timeline.entries.length > 0;
    if (source.loading && !hasTimelineData && !source.error) return LOADING_SKELETON;
    if (source.error) return gatewayErrorScreen(source.errorStatus, source.reload);
    patient = patientSummary.data;
  } else {
    // Caminho legado (Gateway não configurado): comportamento preservado.
    if (patientState.loading) return LOADING_SKELETON;
    if (!patientState.data) {
      return (
        <AccessStatusScreen
          icon="ri-user-unfollow-line"
          message="Paciente não encontrado ou sem acesso."
          actionLabel="Voltar para pacientes"
          actionTo="/patients"
        />
      );
    }
    patient = patientState.data;
  }

  return (
    <div className="-mx-4 -my-6 flex min-h-[calc(100vh-4rem)] flex-col bg-background-100 md:-mx-6 lg:-mx-8 xl:h-[calc(100vh-4rem)] xl:overflow-hidden">
      <ImagingWorkspaceHeader
        patient={patient}
        examCount={gatewayMode ? null : (examsState.data?.length ?? 0)}
        studyCount={studyCount}
        imageCount={imageCount}
        refreshing={refreshing}
        onRefresh={refreshAll}
      />

      <div className="flex min-h-0 flex-1 flex-col xl:flex-row">
        <ClinicalWorkspacesSidebar activeKey={activeWorkspace} onSelect={handleWorkspaceSelect} />

        <div className="flex min-h-0 flex-1 flex-col">
          {compareMode ? (
            <CompareWorkspace
              datasets={compareDatasets}
              layout={layout}
              onLayoutChange={setLayout}
              syncState={syncState}
              onToggleSync={(enabled) => setSyncState((s) => ({ ...s, enabled }))}
              onToggleSyncAxis={(axis: ViewportSyncAxis) =>
                setSyncState((s) => ({
                  ...s,
                  axes: s.axes.includes(axis) ? s.axes.filter((a) => a !== axis) : [...s.axes, axis],
                }))
              }
              retiSyncMode={retiSyncMode}
              onRetiSyncModeChange={setRetiSyncMode}
              activeTools={activeTools}
              onToggleTool={(key) =>
                setActiveTools((prev) => (prev.includes(key) ? prev.filter((t) => t !== key) : [...prev, key]))
              }
              onExit={() => setCompareMode(false)}
            />
          ) : (
            <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
              {/* Study / Series / Instances browser */}
              <section className="hidden w-72 shrink-0 flex-col border-r border-background-200 bg-background-50 lg:flex xl:w-80">
                <div className="flex items-center justify-between gap-2 border-b border-background-200 px-3 py-2.5">
                  <div className="min-w-0">
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-foreground-400">
                      Estudos
                    </p>
                    <p className="truncate text-xs font-semibold text-foreground-900">
                      {selectedDate && selectedModality
                        ? `${selectedDate.split("-").reverse().join("/")} · ${modalityMeta(selectedModality).label}`
                        : "Todos os estudos"}
                    </p>
                  </div>
                  {selectedDate && (
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedDate(null);
                        setSelectedModality(null);
                      }}
                      className="flex h-6 items-center gap-1 whitespace-nowrap rounded-md border border-background-200 px-2 text-[10px] font-medium text-foreground-500 hover:bg-background-100"
                    >
                      <i className="ri-close-line" /> Limpar
                    </button>
                  )}
                </div>
                <div className="min-h-0 flex-1 overflow-y-auto">
                  <StudySeriesBrowser
                    groups={visibleGroups}
                    loading={source.loading}
                    error={source.error}
                    onReload={source.reload}
                    deviceName={deviceName}
                    selectedStudyId={selectedStudyId}
                    onSelectStudy={(id) => {
                      setSelectedStudyId(id);
                      setViewerTarget(null);
                      setOdosMode(false);
                    }}
                    onOpenInViewer={handleOpenInViewer}
                    compareMode={compareSelectMode}
                    compareSelection={compareSelection}
                    onToggleCompareStudy={(id) => toggleCompareStudies([id])}
                    onExpandStudy={loadSeries}
                    onExpandSeries={loadInstances}
                    seriesLoading={source.seriesLoading}
                    instancesLoading={source.instancesLoading}
                  />
                </div>
              </section>

              {/* Central viewer */}
              <div className="flex min-h-[460px] flex-1 flex-col">
                <ViewerShell
                  datasets={normalDatasets}
                  layout={layout}
                  onLayoutChange={setLayout}
                  activeTools={activeTools}
                  onToggleTool={(key) =>
                    setActiveTools((prev) => (prev.includes(key) ? prev.filter((t) => t !== key) : [...prev, key]))
                  }
                  syncState={syncState}
                  onToggleSync={(enabled) => setSyncState((s) => ({ ...s, enabled }))}
                  onToggleSyncAxis={(axis: ViewportSyncAxis) =>
                    setSyncState((s) => ({
                      ...s,
                      axes: s.axes.includes(axis) ? s.axes.filter((a) => a !== axis) : [...s.axes, axis],
                    }))
                  }
                  loadState={browseLoadState}
                  contextLabel={contextLabel}
                  onCompareOdOs={handleCompareOdOs}
                  canCompareOdOs={canCompareOdOs}
                  onOpenCompare={openCompare}
                  compareCount={compareSelection.length}
                />
              </div>
            </div>
          )}
        </div>

        <LongitudinalTimelinePanel
          timeline={source.timeline}
          loading={source.loading}
          error={source.error}
          onReload={source.reload}
          filters={filters}
          onFiltersChange={setFilters}
          devices={deviceOptions}
          view={timelineView}
          onViewChange={setTimelineView}
          compareMode={compareSelectMode}
          onCompareModeChange={setCompareSelectMode}
          compareSelection={compareSelection}
          onToggleCompareStudies={toggleCompareStudies}
          onClearCompare={clearCompare}
          selectedDate={selectedDate}
          selectedModality={selectedModality}
          onSelectCell={handleSelectCell}
          onOpenCompare={openCompare}
          hasMore={source.hasMoreTimeline}
          loadingMore={source.loadingMoreTimeline}
          onLoadMore={source.loadMoreTimeline}
          sourceLabel={sourceLabel}
        />
      </div>
    </div>
  );
}