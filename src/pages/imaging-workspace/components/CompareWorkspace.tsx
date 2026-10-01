import ViewerShell from "./ViewerShell";
import RetiSyncPanel from "./RetiSyncPanel";
import { lateralityShort, modalityMeta } from "@/lib/imagingModalities";
import { formatDatePtBr } from "@/lib/clinicalIds";
import type {
  RetiSyncMode,
  ViewportDataset,
  ViewportLayout,
  ViewportSyncAxis,
  ViewportSyncState,
} from "@/types/imaging";

interface CompareWorkspaceProps {
  datasets: ViewportDataset[];
  layout: ViewportLayout;
  onLayoutChange: (layout: ViewportLayout) => void;
  syncState: ViewportSyncState;
  onToggleSync: (enabled: boolean) => void;
  onToggleSyncAxis: (axis: ViewportSyncAxis) => void;
  retiSyncMode: RetiSyncMode;
  onRetiSyncModeChange: (mode: RetiSyncMode) => void;
  activeTools: string[];
  onToggleTool: (key: string) => void;
  onExit: () => void;
}

/**
 * Workspace de comparação. Múltiplos viewports (2–4) lado a lado,
 * cada um com data/hora, modalidade, lateralidade e equipamento.
 */
export default function CompareWorkspace({
  datasets,
  layout,
  onLayoutChange,
  syncState,
  onToggleSync,
  onToggleSyncAxis,
  retiSyncMode,
  onRetiSyncModeChange,
  activeTools,
  onToggleTool,
  onExit,
}: CompareWorkspaceProps) {
  return (
    <div className="flex h-full min-h-0 flex-col bg-foreground-950">
      <div className="flex flex-wrap items-center gap-2 border-b border-foreground-800/70 px-3 py-2">
        <span className="flex h-6 w-6 items-center justify-center rounded-md bg-accent-500/20 text-accent-300">
          <i className="ri-checkbox-multiple-line text-sm" />
        </span>
        <div className="leading-tight">
          <p className="text-xs font-bold text-foreground-100">Compare Workspace</p>
          <p className="text-[10px] text-foreground-500">
            {datasets.length} estudo{datasets.length === 1 ? "" : "s"} em comparação
          </p>
        </div>

        <div className="ml-auto flex flex-wrap items-center gap-1.5">
          {datasets.slice(0, 4).map((d) => {
            const meta = modalityMeta(d.modality);
            return (
              <span
                key={d.studyId}
                className="flex items-center gap-1.5 rounded-full border border-foreground-800 bg-foreground-900 px-2 py-1 text-[10px] text-foreground-300"
                title={`${meta.label} · ${d.laterality}`}
              >
                <i className={`${meta.icon}`} />
                {d.performedAt ? formatDatePtBr(d.performedAt) : "—"}
                <span className="font-semibold text-foreground-100">{lateralityShort(d.laterality)}</span>
              </span>
            );
          })}
          <button
            type="button"
            onClick={onExit}
            className="flex h-7 items-center gap-1 whitespace-nowrap rounded-md border border-foreground-800 px-2.5 text-[11px] font-medium text-foreground-200 hover:bg-foreground-800/60"
          >
            <i className="ri-close-line" /> Sair da comparação
          </button>
        </div>
      </div>

      <div className="flex flex-1 min-h-0">
        <RetiSyncPanel mode={retiSyncMode} onModeChange={onRetiSyncModeChange} />
        <div className="min-w-0 flex-1">
          <ViewerShell
            datasets={datasets}
            layout={layout}
            onLayoutChange={onLayoutChange}
            activeTools={activeTools}
            onToggleTool={onToggleTool}
            syncState={syncState}
            onToggleSync={onToggleSync}
            onToggleSyncAxis={onToggleSyncAxis}
            loadState="READY"
            contextLabel="RetiSync · Side by Side — overlay/registration serão responsabilidade do RetiSync"
            compareCount={0}
          />
        </div>
      </div>
    </div>
  );
}