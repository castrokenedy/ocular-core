import { useState } from "react";
import { modalityMeta, TIMELINE_CELL_META } from "@/lib/imagingModalities";
import type { TimelineYearGroup } from "@/lib/imagingTimeline";
import type { ClinicalModality } from "@/types/imaging";

interface TimelineYearViewProps {
  groups: TimelineYearGroup[];
  selectedDate: string | null;
  selectedModality: ClinicalModality | null;
  compareMode: boolean;
  compareSelection: string[];
  onSelectCell: (date: string, modality: ClinicalModality) => void;
  onToggleCompareStudies: (studyIds: string[]) => void;
}

function fmtDate(date: string): string {
  const [y, m, d] = date.split("-");
  if (!y || !m || !d) return date;
  return `${d}/${m}/${y}`;
}

/**
 * Visão longitudinal alternativa, agrupada por ano.
 * Permite navegar historicamente sem retornar à tela anterior.
 */
export default function TimelineYearView({
  groups,
  selectedDate,
  selectedModality,
  compareMode,
  compareSelection,
  onSelectCell,
  onToggleCompareStudies,
}: TimelineYearViewProps) {
  const [openYears, setOpenYears] = useState<Record<number, boolean>>(() => {
    const initial: Record<number, boolean> = {};
    groups.slice(0, 1).forEach((g) => {
      initial[g.year] = true;
    });
    return initial;
  });

  if (groups.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center gap-1.5 px-4 py-10 text-center">
        <i className="ri-history-line text-2xl text-foreground-300" />
        <p className="text-xs text-foreground-500">Nenhum registro histórico.</p>
      </div>
    );
  }

  return (
    <div className="space-y-1.5 px-2 py-2">
      {groups.map((group) => {
        const open = openYears[group.year] ?? false;
        return (
          <div key={group.year} className="overflow-hidden rounded-md border border-background-200">
            <button
              type="button"
              onClick={() => setOpenYears((prev) => ({ ...prev, [group.year]: !open }))}
              className="flex w-full items-center gap-2 bg-background-100 px-3 py-2 text-left transition-colors hover:bg-background-200/70"
              aria-expanded={open}
            >
              <i
                className={`ri-arrow-right-s-line text-foreground-400 transition-transform ${
                  open ? "rotate-90" : ""
                }`}
              />
              <span className="font-heading text-sm font-bold text-foreground-950">{group.year}</span>
              <span className="ml-auto rounded-full bg-background-50 px-2 py-0.5 text-[10px] font-semibold text-foreground-500">
                {group.count} registro{group.count === 1 ? "" : "s"}
              </span>
            </button>

            {open && (
              <ul className="divide-y divide-background-100">
                {group.entries.map((entry) => {
                  const meta = entry.modality ? modalityMeta(entry.modality) : null;
                  const cell = TIMELINE_CELL_META[entry.status];
                  const isSelected =
                    selectedDate === entry.date && selectedModality === entry.modality;
                  const inCompare = entry.studyIds.some((id) => compareSelection.includes(id));

                  return (
                    <li key={entry.id} className="flex items-center gap-2 px-3 py-1.5">
                      <span className="w-20 shrink-0 text-[11px] text-foreground-500">
                        {fmtDate(entry.date)}
                      </span>
                      {meta ? (
                        <span className="flex items-center gap-1.5 text-[11px] font-medium text-foreground-700">
                          <i className={`${meta.icon} text-foreground-400`} />
                          {meta.label}
                        </span>
                      ) : (
                        <span className="text-[11px] italic text-foreground-400">
                          Modalidade não informada
                        </span>
                      )}
                      <span
                        className="ml-auto flex items-center gap-1.5"
                        title={cell.label}
                      >
                        <span className={`h-2 w-2 rounded-full ${cell.markerClass}`} />
                        <span className="text-[10px] text-foreground-400">{cell.label}</span>
                      </span>
                      <button
                        type="button"
                        onClick={() => {
                          if (compareMode) onToggleCompareStudies(entry.studyIds);
                          else if (entry.modality) onSelectCell(entry.date, entry.modality);
                        }}
                        className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-md text-xs transition-colors ${
                          isSelected || inCompare
                            ? "bg-accent-100 text-accent-700"
                            : "text-foreground-400 hover:bg-background-100 hover:text-foreground-700"
                        }`}
                        title={compareMode ? "Adicionar/remover da comparação" : "Abrir na timeline"}
                      >
                        <i className={compareMode ? "ri-add-line" : "ri-arrow-right-s-line"} />
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        );
      })}
    </div>
  );
}