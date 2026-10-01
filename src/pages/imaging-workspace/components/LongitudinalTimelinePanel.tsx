import { useMemo } from "react";
import {
  buildTimelineMatrix,
  filterTimelineEntries,
  groupTimelineByYear,
  type ViewerTimelineFilters,
} from "@/lib/imagingTimeline";
import { MAX_COMPARE, MIN_COMPARE } from "@/services/viewer.service";
import type { ImagingTimeline, ClinicalModality } from "@/types/imaging";
import TimelineFilters from "./TimelineFilters";
import TimelineLegend from "./TimelineLegend";
import TimelineMatrix from "./TimelineMatrix";
import TimelineYearView from "./TimelineYearView";

type TimelineView = "matrix" | "year";

interface LongitudinalTimelinePanelProps {
  timeline: ImagingTimeline;
  loading: boolean;
  error: string | null;
  onReload: () => void;
  filters: ViewerTimelineFilters;
  onFiltersChange: (f: ViewerTimelineFilters) => void;
  devices: Array<{ id: string; name: string }>;
  view: TimelineView;
  onViewChange: (v: TimelineView) => void;
  compareMode: boolean;
  onCompareModeChange: (v: boolean) => void;
  compareSelection: string[];
  onToggleCompareStudies: (studyIds: string[]) => void;
  onClearCompare: () => void;
  selectedDate: string | null;
  selectedModality: ClinicalModality | null;
  onSelectCell: (date: string, modality: ClinicalModality) => void;
  onOpenCompare: () => void;
  // Sprint 04E-B — paginação por cursor do Viewer API (§12)
  hasMore?: boolean;
  loadingMore?: boolean;
  onLoadMore?: () => void;
  sourceLabel?: string;
}

/**
 * Sidebar direita — TIMELINE LONGITUDINAL.
 * Matriz DATA × MODALIDADE + visão por ano + filtros + legenda + seleção p/ Compare.
 */
export default function LongitudinalTimelinePanel({
  timeline,
  loading,
  error,
  onReload,
  filters,
  onFiltersChange,
  devices,
  view,
  onViewChange,
  compareMode,
  onCompareModeChange,
  compareSelection,
  onToggleCompareStudies,
  onClearCompare,
  selectedDate,
  selectedModality,
  onSelectCell,
  onOpenCompare,
  hasMore = false,
  loadingMore = false,
  onLoadMore,
  sourceLabel,
}: LongitudinalTimelinePanelProps) {
  const filtered = useMemo(
    () => filterTimelineEntries(timeline.entries, filters),
    [timeline.entries, filters]
  );
  const matrix = useMemo(() => buildTimelineMatrix(filtered), [filtered]);
  const yearGroups = useMemo(() => groupTimelineByYear(filtered), [filtered]);

  const canCompare = compareSelection.length >= MIN_COMPARE;

  return (
    <aside className="flex w-full flex-col border-t border-background-200 bg-background-50 xl:w-[400px] xl:shrink-0 xl:border-l xl:border-t-0">
      <div className="flex items-center justify-between gap-2 border-b border-background-200 px-3 py-2.5">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-wider text-foreground-400">
            Timeline Longitudinal
          </p>
          <p className="text-xs font-semibold text-foreground-900">
            {filtered.length} registro{filtered.length === 1 ? "" : "s"}
          </p>
        </div>
        <div className="flex items-center gap-1 rounded-md bg-background-100 p-0.5">
          {(
            [
              { key: "matrix" as TimelineView, icon: "ri-grid-fill", label: "Matriz" },
              { key: "year" as TimelineView, icon: "ri-history-line", label: "Anual" },
            ]
          ).map((v) => (
            <button
              key={v.key}
              type="button"
              onClick={() => onViewChange(v.key)}
              title={v.label}
              className={`flex items-center gap-1 rounded px-2 py-1 text-[10px] font-semibold transition-colors ${
                view === v.key
                  ? "bg-background-50 text-foreground-900"
                  : "text-foreground-500 hover:text-foreground-800"
              }`}
            >
              <i className={v.icon} />
              {v.label}
            </button>
          ))}
        </div>
      </div>

      <div className="space-y-2.5 border-b border-background-200 px-3 py-2.5">
        <TimelineFilters filters={filters} onChange={onFiltersChange} devices={devices} />

        <div className="flex items-center justify-between gap-2">
          <TimelineLegend />
          <button
            type="button"
            onClick={() => {
              onCompareModeChange(!compareMode);
              if (compareMode) onClearCompare();
            }}
            className={`flex h-7 shrink-0 items-center gap-1 whitespace-nowrap rounded-md border px-2 text-[11px] font-semibold transition-colors ${
              compareMode
                ? "border-accent-400 bg-accent-50 text-accent-700"
                : "border-background-200 bg-background-50 text-foreground-600 hover:bg-background-100"
            }`}
            aria-pressed={compareMode}
          >
            <i className="ri-checkbox-multiple-line" /> Comparar
          </button>
        </div>

        {compareMode && (
          <div className="flex items-center justify-between gap-2 rounded-md border border-accent-200 bg-accent-50/60 px-2.5 py-2">
            <p className="text-[11px] text-accent-800">
              <span className="font-bold">{compareSelection.length}</span> / {MAX_COMPARE} estudos
              selecionados
            </p>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={onClearCompare}
                disabled={compareSelection.length === 0}
                className="whitespace-nowrap rounded-md px-2 py-1 text-[10px] font-medium text-accent-700 hover:bg-accent-100 disabled:opacity-40"
              >
                Limpar
              </button>
              <button
                type="button"
                onClick={onOpenCompare}
                disabled={!canCompare}
                title={canCompare ? "Abrir workspace de comparação" : `Selecione ao menos ${MIN_COMPARE} estudos`}
                className="whitespace-nowrap rounded-md bg-accent-500 px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide text-background-50 hover:bg-accent-600 disabled:cursor-not-allowed disabled:opacity-50"
              >
                Compare
              </button>
            </div>
          </div>
        )}
      </div>

      <div className="flex-1 overflow-y-auto">
        {loading ? (
          <div className="space-y-2 p-3">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="h-6 animate-pulse rounded bg-background-100" />
            ))}
          </div>
        ) : error ? (
          <div className="flex flex-col items-center gap-2 px-4 py-10 text-center">
            <i className="ri-error-warning-line text-2xl text-foreground-400" />
            <p className="text-xs text-foreground-600">{error}</p>
            <button
              type="button"
              onClick={onReload}
              className="whitespace-nowrap rounded-md bg-primary-500 px-3 py-1.5 text-xs font-semibold text-background-50 hover:bg-primary-600"
            >
              Tentar novamente
            </button>
          </div>
        ) : timeline.entries.length === 0 ? (
          <div className="flex flex-col items-center gap-2 px-4 py-12 text-center">
            <i className="ri-calendar-2-line text-3xl text-foreground-300" />
            <p className="text-xs font-medium text-foreground-600">
              Ainda não há exames ou estudos de imagem.
            </p>
            <p className="text-[11px] text-foreground-400">
              A timeline é construída a partir de exames e estudos reais do paciente.
            </p>
          </div>
        ) : view === "matrix" ? (
          <TimelineMatrix
            matrix={matrix}
            selectedDate={selectedDate}
            selectedModality={selectedModality}
            compareMode={compareMode}
            compareSelection={compareSelection}
            onSelectCell={onSelectCell}
            onToggleCompareStudies={onToggleCompareStudies}
          />
        ) : (
          <TimelineYearView
            groups={yearGroups}
            selectedDate={selectedDate}
            selectedModality={selectedModality}
            compareMode={compareMode}
            compareSelection={compareSelection}
            onSelectCell={onSelectCell}
            onToggleCompareStudies={onToggleCompareStudies}
          />
        )}

        {hasMore && !loading && !error && timeline.entries.length > 0 && (
          <div className="border-t border-background-100 px-3 py-2.5">
            <button
              type="button"
              onClick={onLoadMore}
              disabled={loadingMore}
              className="flex w-full items-center justify-center gap-1.5 whitespace-nowrap rounded-md border border-background-200 bg-background-50 px-3 py-1.5 text-[11px] font-medium text-foreground-600 hover:bg-background-100 disabled:opacity-50"
            >
              <i className={loadingMore ? "ri-loader-4-line animate-spin" : "ri-history-line"} />
              {loadingMore ? "Carregando mais exames…" : "Carregar mais exames"}
            </button>
            <p className="mt-1 text-center text-[9px] text-foreground-400">
              {sourceLabel ? `${sourceLabel} · ` : ""}paginação por cursor
            </p>
          </div>
        )}
      </div>
    </aside>
  );
}