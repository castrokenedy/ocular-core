import {
  CLINICAL_MODALITY_ORDER,
  mergeLaterality,
  worstCellStatus,
} from "@/lib/imagingModalities";
import type {
  ClinicalModality,
  ImagingTimeline,
  ImagingTimelineEntry,
  Laterality,
  TimelineCellStatus,
} from "@/types/imaging";

// ─────────────────────────────────────────────────────────────
// Filtros da timeline (estado de UI puro)
// ─────────────────────────────────────────────────────────────

export type TimelinePeriod = "all" | "12m" | "24m" | "60m";

export interface ViewerTimelineFilters {
  modality: ClinicalModality | "all";
  laterality: Laterality | "all";
  status: TimelineCellStatus | "all";
  deviceId: string | "all";
  period: TimelinePeriod;
  search: string;
}

export const DEFAULT_TIMELINE_FILTERS: ViewerTimelineFilters = {
  modality: "all",
  laterality: "all",
  status: "all",
  deviceId: "all",
  period: "all",
  search: "",
};

export const PERIOD_OPTIONS: Array<{ value: TimelinePeriod; label: string }> = [
  { value: "all", label: "Todo o histórico" },
  { value: "12m", label: "Últimos 12 meses" },
  { value: "24m", label: "Últimos 24 meses" },
  { value: "60m", label: "Últimos 5 anos" },
];

function periodCutoff(period: TimelinePeriod, now: number): number | null {
  const month = 30 * 24 * 3600 * 1000;
  switch (period) {
    case "12m":
      return now - 12 * month;
    case "24m":
      return now - 24 * month;
    case "60m":
      return now - 60 * month;
    default:
      return null;
  }
}

export function filterTimelineEntries(
  entries: ImagingTimelineEntry[],
  filters: ViewerTimelineFilters
): ImagingTimelineEntry[] {
  const cutoff = periodCutoff(filters.period, Date.now());
  const term = filters.search.trim().toLowerCase();

  return entries.filter((e) => {
    if (filters.modality !== "all" && e.modality !== filters.modality) return false;
    if (filters.laterality !== "all" && e.laterality !== filters.laterality) return false;
    if (filters.status !== "all" && e.status !== filters.status) return false;
    if (filters.deviceId !== "all" && e.deviceId !== filters.deviceId) return false;
    if (cutoff !== null) {
      const t = new Date(e.occurredAt).getTime();
      if (!Number.isNaN(t) && t < cutoff) return false;
    }
    if (term) {
      const hay = `${e.date} ${e.modality ?? ""} ${e.laterality}`.toLowerCase();
      if (!hay.includes(term)) return false;
    }
    return true;
  });
}

// ─────────────────────────────────────────────────────────────
// Matriz longitudinal (date × modality)
// ─────────────────────────────────────────────────────────────

export interface TimelineMatrixRow {
  date: string;
  occurredAt: string;
  cells: Partial<Record<ClinicalModality, ImagingTimelineEntry>>;
}

export interface TimelineMatrix {
  columns: ClinicalModality[];
  rows: TimelineMatrixRow[];
}

function mergeEntry(
  current: ImagingTimelineEntry | undefined,
  incoming: ImagingTimelineEntry
): ImagingTimelineEntry {
  if (!current) return incoming;
  return {
    ...current,
    status: worstCellStatus(current.status, incoming.status),
    laterality: mergeLaterality(current.laterality, incoming.laterality),
    studyIds: Array.from(new Set([...current.studyIds, ...incoming.studyIds])),
    examIds: Array.from(new Set([...current.examIds, ...incoming.examIds])),
    deviceId: current.deviceId ?? incoming.deviceId,
  };
}

export function buildTimelineMatrix(entries: ImagingTimelineEntry[]): TimelineMatrix {
  const columnsSet = new Set<ClinicalModality>();
  const byDate = new Map<string, TimelineMatrixRow>();

  entries.forEach((e) => {
    if (!e.modality) return;
    columnsSet.add(e.modality);
    if (!byDate.has(e.date)) {
      byDate.set(e.date, { date: e.date, occurredAt: e.occurredAt, cells: {} });
    }
    const row = byDate.get(e.date) as TimelineMatrixRow;
    row.cells[e.modality] = mergeEntry(row.cells[e.modality], e);
    if (new Date(e.occurredAt) > new Date(row.occurredAt)) row.occurredAt = e.occurredAt;
  });

  const columns = CLINICAL_MODALITY_ORDER.filter((m) => columnsSet.has(m));
  const rows = Array.from(byDate.values()).sort((a, b) => (a.date < b.date ? 1 : -1));
  return { columns, rows };
}

// ─────────────────────────────────────────────────────────────
// Visão alternativa por ano
// ─────────────────────────────────────────────────────────────

export interface TimelineYearGroup {
  year: number;
  count: number;
  entries: ImagingTimelineEntry[];
}

export function groupTimelineByYear(entries: ImagingTimelineEntry[]): TimelineYearGroup[] {
  const map = new Map<number, ImagingTimelineEntry[]>();
  entries.forEach((e) => {
    const year = Number(e.date.slice(0, 4)) || new Date(e.occurredAt).getFullYear();
    const arr = map.get(year) ?? [];
    arr.push(e);
    map.set(year, arr);
  });
  return Array.from(map.entries())
    .map(([year, list]) => ({
      year,
      count: list.length,
      entries: [...list].sort((a, b) => (a.occurredAt < b.occurredAt ? 1 : -1)),
    }))
    .sort((a, b) => b.year - a.year);
}

/** Filtra a timeline e devolve apenas os estudos que pertencem a um conjunto de células. */
export function studyIdsForCell(
  entries: ImagingTimelineEntry[],
  date: string,
  modality: ClinicalModality
): string[] {
  const ids = new Set<string>();
  entries.forEach((e) => {
    if (e.date === date && e.modality === modality) e.studyIds.forEach((id) => ids.add(id));
  });
  return Array.from(ids);
}

export function timelineIsEmpty(timeline: ImagingTimeline | null | undefined): boolean {
  return !timeline || timeline.entries.length === 0;
}