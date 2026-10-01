import { useState } from "react";
import {
  CLINICAL_MODALITY_ORDER,
  LATERALITY_OPTIONS,
  modalityMeta,
  TIMELINE_CELL_META,
} from "@/lib/imagingModalities";
import { DEFAULT_TIMELINE_FILTERS, PERIOD_OPTIONS, type ViewerTimelineFilters } from "@/lib/imagingTimeline";
import type { Laterality, TimelineCellStatus } from "@/types/imaging";

interface TimelineFiltersProps {
  filters: ViewerTimelineFilters;
  onChange: (filters: ViewerTimelineFilters) => void;
  devices: Array<{ id: string; name: string }>;
}

const STATUS_OPTIONS: TimelineCellStatus[] = [
  "available",
  "processing",
  "warning",
  "unavailable",
];

const selectClass =
  "w-full rounded-md border border-background-200 bg-background-50 px-2 py-1.5 text-xs text-foreground-900 focus:border-primary-400 focus:outline-none";

/**
 * Filtros da timeline. Básicos sempre visíveis; avançados (período, equipamento,
 * lateralidade, status) recolhidos para não sobrecarregar a interface.
 */
export default function TimelineFilters({ filters, onChange, devices }: TimelineFiltersProps) {
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const patch = (partial: Partial<ViewerTimelineFilters>) => onChange({ ...filters, ...partial });

  const activeAdvancedCount = [
    filters.period !== "all",
    filters.laterality !== "all",
    filters.status !== "all",
    filters.deviceId !== "all",
  ].filter(Boolean).length;

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2">
        <div className="relative flex-1">
          <i className="ri-search-line pointer-events-none absolute left-2 top-1/2 -translate-y-1/2 text-xs text-foreground-400" />
          <input
            type="text"
            value={filters.search}
            onChange={(e) => patch({ search: e.target.value })}
            placeholder="Buscar por data..."
            className="w-full rounded-md border border-background-200 bg-background-50 py-1.5 pl-7 pr-2 text-xs text-foreground-900 placeholder:text-foreground-400 focus:border-primary-400 focus:outline-none"
          />
        </div>
        <button
          type="button"
          onClick={() => setAdvancedOpen((v) => !v)}
          className={`flex h-7 items-center gap-1 whitespace-nowrap rounded-md border px-2 text-[11px] font-medium transition-colors ${
            advancedOpen || activeAdvancedCount > 0
              ? "border-primary-300 bg-primary-50 text-primary-700"
              : "border-background-200 bg-background-50 text-foreground-600 hover:bg-background-100"
          }`}
          aria-expanded={advancedOpen}
        >
          <i className="ri-filter-3-line" />
          Filtros
          {activeAdvancedCount > 0 && (
            <span className="flex h-4 w-4 items-center justify-center rounded-full bg-primary-500 text-[9px] font-bold text-background-50">
              {activeAdvancedCount}
            </span>
          )}
        </button>
      </div>

      <select
        value={filters.modality}
        onChange={(e) => patch({ modality: e.target.value as ViewerTimelineFilters["modality"] })}
        className={selectClass}
        aria-label="Filtrar por modalidade"
      >
        <option value="all">Todas as modalidades</option>
        {CLINICAL_MODALITY_ORDER.map((m) => (
          <option key={m} value={m}>
            {modalityMeta(m).label}
          </option>
        ))}
      </select>

      {advancedOpen && (
        <div className="space-y-2 rounded-md border border-background-200 bg-background-50 p-2">
          <div>
            <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wider text-foreground-400">
              Período
            </label>
            <select
              value={filters.period}
              onChange={(e) => patch({ period: e.target.value as ViewerTimelineFilters["period"] })}
              className={selectClass}
            >
              {PERIOD_OPTIONS.map((p) => (
                <option key={p.value} value={p.value}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wider text-foreground-400">
              Lateralidade
            </label>
            <select
              value={filters.laterality}
              onChange={(e) => patch({ laterality: e.target.value as Laterality | "all" })}
              className={selectClass}
            >
              <option value="all">OD / OS / OU</option>
              {LATERALITY_OPTIONS.map((l) => (
                <option key={l} value={l}>
                  {l === "NA" ? "Não informada" : l}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wider text-foreground-400">
              Status
            </label>
            <select
              value={filters.status}
              onChange={(e) => patch({ status: e.target.value as TimelineCellStatus | "all" })}
              className={selectClass}
            >
              <option value="all">Todos os estados</option>
              {STATUS_OPTIONS.map((s) => (
                <option key={s} value={s}>
                  {TIMELINE_CELL_META[s].label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wider text-foreground-400">
              Equipamento / Unidade
            </label>
            <select
              value={filters.deviceId}
              onChange={(e) => patch({ deviceId: e.target.value })}
              className={selectClass}
              disabled={devices.length === 0}
            >
              <option value="all">{devices.length === 0 ? "Nenhum equipamento" : "Todos"}</option>
              {devices.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            onClick={() => onChange({ ...DEFAULT_TIMELINE_FILTERS, modality: filters.modality })}
            className="w-full whitespace-nowrap rounded-md border border-background-200 px-2 py-1.5 text-[11px] font-medium text-foreground-600 hover:bg-background-100"
          >
            <i className="ri-restart-line mr-1" /> Limpar filtros avançados
          </button>
        </div>
      )}
    </div>
  );
}