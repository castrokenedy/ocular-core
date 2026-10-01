import { TIMELINE_CELL_META } from "@/lib/imagingModalities";
import type { TimelineCellStatus } from "@/types/imaging";

const LEGEND_ORDER: TimelineCellStatus[] = [
  "available",
  "selected",
  "processing",
  "warning",
  "unavailable",
];

/**
 * Legenda discreta da timeline.
 * Cada estado possui forma/ícone próprios — a cor não é o único sinal.
 */
export default function TimelineLegend() {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
      {LEGEND_ORDER.map((status) => {
        const meta = TIMELINE_CELL_META[status];
        return (
          <span
            key={status}
            className="flex items-center gap-1.5 text-[10px] font-medium text-foreground-500"
            title={meta.label}
          >
            <span
              className={`flex h-3 w-3 items-center justify-center rounded-full ${meta.markerClass}`}
            >
              {meta.shape === "processing" && (
                <i className="ri-loader-4-line animate-spin text-[8px] text-secondary-700" />
              )}
              {meta.shape === "warning" && (
                <i className="ri-alert-line text-[8px] text-background-50" />
              )}
            </span>
            {meta.label}
          </span>
        );
      })}
    </div>
  );
}