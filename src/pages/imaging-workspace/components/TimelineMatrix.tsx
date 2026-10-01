import { modalityMeta, TIMELINE_CELL_META } from "@/lib/imagingModalities";
import type { TimelineMatrix as TimelineMatrixModel } from "@/lib/imagingTimeline";
import type { ClinicalModality, ImagingTimelineEntry } from "@/types/imaging";

interface TimelineMatrixProps {
  matrix: TimelineMatrixModel;
  selectedDate: string | null;
  selectedModality: ClinicalModality | null;
  compareMode: boolean;
  compareSelection: string[];
  onSelectCell: (date: string, modality: ClinicalModality) => void;
  onToggleCompareStudies: (studyIds: string[]) => void;
}

function shortDate(date: string): string {
  const [y, m, d] = date.split("-");
  if (!y || !m || !d) return date;
  return `${d}/${m}/${y.slice(2)}`;
}

function Marker({ status }: { status: ImagingTimelineEntry["status"] }) {
  const meta = TIMELINE_CELL_META[status];
  return (
    <span className={`flex h-4 w-4 items-center justify-center rounded-full ${meta.markerClass}`}>
      {meta.shape === "processing" && (
        <i className="ri-loader-4-line animate-spin text-[9px] text-secondary-700" />
      )}
      {meta.shape === "warning" && <i className="ri-alert-line text-[9px] text-background-50" />}
    </span>
  );
}

/**
 * Matriz longitudinal DATA × MODALIDADE.
 * Cada célula é um botão; quando compareMode está ativo, clicar adiciona/remove
 * os estudos daquela célula na seleção de comparação (2–4).
 */
export default function TimelineMatrix({
  matrix,
  selectedDate,
  selectedModality,
  compareMode,
  compareSelection,
  onSelectCell,
  onToggleCompareStudies,
}: TimelineMatrixProps) {
  if (matrix.rows.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center gap-1.5 px-4 py-10 text-center">
        <i className="ri-calendar-line text-2xl text-foreground-300" />
        <p className="text-xs text-foreground-500">Nenhum registro no período filtrado.</p>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse">
        <thead>
          <tr>
            <th className="sticky left-0 z-10 bg-background-50 px-2 py-1.5 text-left text-[10px] font-semibold uppercase tracking-wider text-foreground-400">
              Data
            </th>
            {matrix.columns.map((m) => {
              const meta = modalityMeta(m);
              return (
                <th
                  key={m}
                  title={meta.label}
                  className="px-1 py-1.5 text-center text-[9px] font-semibold uppercase tracking-wide text-foreground-400"
                >
                  {meta.short}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {matrix.rows.map((row) => {
            const rowStudyIds = Array.from(
              new Set(
                Object.values(row.cells)
                  .flatMap((cell) => cell?.studyIds ?? [])
              )
            );
            const rowFullySelected =
              rowStudyIds.length > 0 && rowStudyIds.every((id) => compareSelection.includes(id));

            return (
              <tr key={row.date} className="group border-t border-background-100">
                <td className="sticky left-0 z-10 bg-background-50 px-2 py-1.5">
                  <div className="flex items-center gap-1.5">
                    {compareMode && rowStudyIds.length > 0 && (
                      <button
                        type="button"
                        onClick={() => onToggleCompareStudies(rowStudyIds)}
                        title="Selecionar todos os estudos desta data"
                        className={`flex h-4 w-4 shrink-0 items-center justify-center rounded border text-[9px] ${
                          rowFullySelected
                            ? "border-accent-500 bg-accent-500 text-background-50"
                            : "border-background-300 text-transparent hover:border-accent-400"
                        }`}
                      >
                        <i className="ri-check-line" />
                      </button>
                    )}
                    <span className="whitespace-nowrap text-[11px] font-semibold text-foreground-800">
                      {shortDate(row.date)}
                    </span>
                  </div>
                </td>

                {matrix.columns.map((m) => {
                  const cell = row.cells[m];
                  const isSelected = selectedDate === row.date && selectedModality === m;
                  const inCompare = (cell?.studyIds ?? []).some((id) =>
                    compareSelection.includes(id)
                  );

                  if (!cell) {
                    return (
                      <td key={m} className="px-1 py-1.5 text-center">
                        <span className="mx-auto flex h-4 w-4 items-center justify-center">
                          <i className="ri-subtract-line text-[11px] text-background-300" />
                        </span>
                      </td>
                    );
                  }

                  const meta = TIMELINE_CELL_META[cell.status];
                  const label = `${shortDate(row.date)} · ${modalityMeta(m).label} · ${
                    meta.label
                  }`;

                  return (
                    <td key={m} className="px-1 py-1.5 text-center">
                      <button
                        type="button"
                        title={label}
                        aria-label={label}
                        aria-pressed={isSelected || inCompare}
                        onClick={() => {
                          if (compareMode) onToggleCompareStudies(cell.studyIds);
                          else onSelectCell(row.date, m);
                        }}
                        className={`mx-auto flex h-6 w-6 items-center justify-center rounded-md transition-colors hover:bg-background-100 ${
                          isSelected || inCompare ? "ring-1 ring-accent-400" : ""
                        }`}
                      >
                        <Marker status={cell.status} />
                      </button>
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}