import { useEffect, useMemo, useRef, useState } from "react";
import { layoutGridClass, layoutViewportCount } from "@/lib/viewerWorkspaces";
import type {
  ViewerLoadState,
  ViewportDataset,
  ViewportLayout,
  ViewportSyncAxis,
  ViewportSyncState,
} from "@/types/imaging";
import ViewerToolbar from "./ViewerToolbar";
import Viewport from "./Viewport";

interface ViewerShellProps {
  datasets: ViewportDataset[];
  layout: ViewportLayout;
  onLayoutChange: (layout: ViewportLayout) => void;
  activeTools: string[];
  onToggleTool: (key: string) => void;
  syncState: ViewportSyncState;
  onToggleSync: (enabled: boolean) => void;
  onToggleSyncAxis: (axis: ViewportSyncAxis) => void;
  loadState: ViewerLoadState;
  contextLabel?: string;
  onCompareOdOs?: () => void;
  canCompareOdOs?: boolean;
  onOpenCompare?: () => void;
  compareCount: number;
}

/**
 * Shell central do viewer: toolbar + grade de viewports (1×1 … 3×1).
 * Pronto para múltiplos viewports e sincronização de UI (zoom/pan).
 */
export default function ViewerShell({
  datasets,
  layout,
  onLayoutChange,
  activeTools,
  onToggleTool,
  syncState,
  onToggleSync,
  onToggleSyncAxis,
  loadState,
  contextLabel,
  onCompareOdOs,
  canCompareOdOs,
  onOpenCompare,
  compareCount,
}: ViewerShellProps) {
  const count = layoutViewportCount(layout);
  const shellRef = useRef<HTMLDivElement>(null);
  const [zooms, setZooms] = useState<number[]>(() => Array.from({ length: count }, () => 1));

  useEffect(() => {
    setZooms((prev) => {
      const next = Array.from({ length: count }, (_, i) => prev[i] ?? 1);
      return next;
    });
  }, [count]);

  const syncZoom = syncState.enabled && syncState.axes.includes("zoom");

  const setZoom = (index: number, value: number) => {
    setZooms((prev) => {
      if (syncZoom) return prev.map(() => value);
      const next = [...prev];
      next[index] = value;
      return next;
    });
  };

  const step = (index: number, delta: number) => {
    const current = zooms[index] ?? 1;
    setZoom(index, +Math.min(6, Math.max(0.25, current + delta)).toFixed(2));
  };

  const resetAll = () => setZooms(Array.from({ length: count }, () => 1));
  const fitAll = () => setZooms(Array.from({ length: count }, () => 1));
  const actualAll = () => setZooms(Array.from({ length: count }, () => 2.5));

  const primaryZoom = zooms[0] ?? 1;

  const viewports = useMemo(
    () => Array.from({ length: count }, (_, i) => datasets[i] ?? null),
    [count, datasets]
  );

  /** Estado honesto por viewport (§17/§23): sem derivado nem URL -> não é READY. */
  function stateFor(dataset: ViewportDataset | null): ViewerLoadState {
    if (!dataset) return "EMPTY";
    const ps = dataset.processingStatus;
    if (ps === "PROCESSING" || ps === "RECEIVED" || ps === "STORED") return "PROCESSING";
    if (ps === "FAILED") return "ERROR";
    if (ps === "UNSUPPORTED") return "UNSUPPORTED";
    if (loadState === "PROCESSING" || loadState === "ERROR") return loadState;
    if (!dataset.url && !dataset.previewDerivativeId) return "UNSUPPORTED";
    return loadState;
  }

  function toggleFullscreen() {
    const el = shellRef.current;
    if (!el) return;
    if (document.fullscreenElement) document.exitFullscreen();
    else el.requestFullscreen?.();
  }

  return (
    <div ref={shellRef} className="flex h-full min-h-0 flex-col bg-foreground-950">
      <ViewerToolbar
        layout={layout}
        onLayoutChange={onLayoutChange}
        zoomPercent={Math.round(primaryZoom * 100)}
        onZoomIn={() => step(0, 0.25)}
        onZoomOut={() => step(0, -0.25)}
        onFit={fitAll}
        onActual={actualAll}
        onReset={resetAll}
        activeTools={activeTools}
        onToggleTool={onToggleTool}
        syncState={syncState}
        onToggleSync={onToggleSync}
        onToggleSyncAxis={onToggleSyncAxis}
        onFullscreen={toggleFullscreen}
        onCompareOdOs={onCompareOdOs}
        canCompareOdOs={canCompareOdOs}
        onOpenCompare={onOpenCompare}
        compareCount={compareCount}
      />

      {contextLabel && (
        <div className="flex items-center gap-2 border-b border-foreground-800/70 px-3 py-1">
          <i className="ri-focus-3-line text-[11px] text-foreground-500" />
          <span className="truncate text-[10px] font-medium text-foreground-400">{contextLabel}</span>
        </div>
      )}

      <div className={`grid flex-1 min-h-0 gap-1.5 p-1.5 ${layoutGridClass(layout)}`}>
        {viewports.map((dataset, i) => (
          <Viewport
            key={i}
            dataset={dataset}
            zoom={zooms[i] ?? 1}
            activeTools={activeTools}
            loadState={stateFor(dataset)}
            synced={syncState.enabled}
            onZoomChange={(z) => setZoom(i, z)}
          />
        ))}
      </div>
    </div>
  );
}