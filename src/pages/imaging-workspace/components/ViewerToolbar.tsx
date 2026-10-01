import { useEffect, useRef, useState } from "react";
import { VIEWER_LAYOUTS, VIEWER_TOOLS, VIEWPORT_SYNC_AXES, SYNC_DISCLAIMER } from "@/lib/viewerWorkspaces";
import type { ViewportLayout, ViewportSyncAxis, ViewportSyncState } from "@/types/imaging";

interface ViewerToolbarProps {
  layout: ViewportLayout;
  onLayoutChange: (layout: ViewportLayout) => void;
  zoomPercent: number;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onFit: () => void;
  onActual: () => void;
  onReset: () => void;
  activeTools: string[];
  onToggleTool: (key: string) => void;
  syncState: ViewportSyncState;
  onToggleSync: (enabled: boolean) => void;
  onToggleSyncAxis: (axis: ViewportSyncAxis) => void;
  onFullscreen: () => void;
  onCompareOdOs?: () => void;
  canCompareOdOs?: boolean;
  onOpenCompare?: () => void;
  compareCount?: number;
  showLayouts?: boolean;
}

const iconBtn =
  "flex h-7 w-7 items-center justify-center rounded-md text-sm transition-colors";
const divider = "mx-1 h-5 w-px bg-foreground-800/70";

/**
 * Toolbar do viewer. Ferramentas inexistentes ficam disabled com tooltip.
 * "Synchronize" é apenas estado de UI (não é registro anatômico).
 */
export default function ViewerToolbar({
  layout,
  onLayoutChange,
  zoomPercent,
  onZoomIn,
  onZoomOut,
  onFit,
  onActual,
  onReset,
  activeTools,
  onToggleTool,
  syncState,
  onToggleSync,
  onToggleSyncAxis,
  onFullscreen,
  onCompareOdOs,
  canCompareOdOs = false,
  onOpenCompare,
  compareCount = 0,
  showLayouts = true,
}: ViewerToolbarProps) {
  const [syncOpen, setSyncOpen] = useState(false);
  const syncRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function onClick(e: MouseEvent) {
      if (syncRef.current && !syncRef.current.contains(e.target as Node)) setSyncOpen(false);
    }
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  const toolIcon: Record<string, string> = {
    pan: "ri-drag-move-line",
    fit: "ri-fullscreen-line",
    actual: "ri-aspect-ratio-line",
  };

  return (
    <div className="flex flex-wrap items-center gap-1 border-b border-foreground-800/70 px-2 py-1.5">
      {/* Zoom */}
      <div className="flex items-center gap-0.5">
        <button type="button" onClick={onZoomOut} className={`${iconBtn} text-foreground-200 hover:bg-foreground-800/60`} title="Diminuir zoom" aria-label="Diminuir zoom">
          <i className="ri-zoom-out-line" />
        </button>
        <span className="w-11 text-center text-[11px] font-medium text-foreground-300">{zoomPercent}%</span>
        <button type="button" onClick={onZoomIn} className={`${iconBtn} text-foreground-200 hover:bg-foreground-800/60`} title="Aumentar zoom" aria-label="Aumentar zoom">
          <i className="ri-zoom-in-line" />
        </button>
        <button type="button" onClick={onReset} className={`${iconBtn} text-foreground-200 hover:bg-foreground-800/60`} title="Redefinir" aria-label="Redefinir">
          <i className="ri-arrow-go-back-line" />
        </button>
      </div>

      <span className={divider} />

      {/* Pan / fit / 1:1 */}
      <div className="flex items-center gap-0.5">
        <button
          type="button"
          onClick={() => onToggleTool("pan")}
          className={`${iconBtn} ${activeTools.includes("pan") ? "bg-accent-500 text-background-50" : "text-foreground-200 hover:bg-foreground-800/60"}`}
          title="Pan"
          aria-pressed={activeTools.includes("pan")}
        >
          <i className={toolIcon.pan} />
        </button>
        <button type="button" onClick={onFit} className={`${iconBtn} text-foreground-200 hover:bg-foreground-800/60`} title="Ajustar à tela" aria-label="Ajustar à tela">
          <i className={toolIcon.fit} />
        </button>
        <button type="button" onClick={onActual} className={`${iconBtn} text-foreground-200 hover:bg-foreground-800/60`} title="Tamanho real (1:1)" aria-label="Tamanho real">
          <i className={toolIcon.actual} />
        </button>
      </div>

      <span className={divider} />

      {/* Prepared tools (disabled) */}
      <div className="flex items-center gap-0.5">
        {VIEWER_TOOLS.filter((t) => !["pan", "fit", "actual"].includes(t.key)).map((t) => (
          <button
            key={t.key}
            type="button"
            disabled
            title={t.label}
            className={`${iconBtn} cursor-not-allowed text-foreground-600`}
          >
            <i className={t.icon} />
          </button>
        ))}
      </div>

      {showLayouts && (
        <>
          <span className={divider} />
          <div className="flex items-center gap-0.5">
            {VIEWER_LAYOUTS.map((l) => (
              <button
                key={l.key}
                type="button"
                onClick={() => onLayoutChange(l.key)}
                title={`Layout ${l.label}`}
                aria-pressed={layout === l.key}
                className={`${iconBtn} ${layout === l.key ? "bg-accent-500 text-background-50" : "text-foreground-200 hover:bg-foreground-800/60"}`}
              >
                <i className={l.icon} />
              </button>
            ))}
          </div>
        </>
      )}

      <span className={divider} />

      {/* Synchronize (UI only) */}
      <div className="relative" ref={syncRef}>
        <button
          type="button"
          onClick={() => setSyncOpen((v) => !v)}
          title={SYNC_DISCLAIMER}
          className={`flex h-7 items-center gap-1 rounded-md px-2 text-[11px] font-medium transition-colors ${
            syncState.enabled ? "bg-accent-500 text-background-50" : "text-foreground-200 hover:bg-foreground-800/60"
          }`}
          aria-pressed={syncState.enabled}
        >
          <i className="ri-link" /> Synchronize
        </button>

        {syncOpen && (
          <div className="absolute left-0 top-9 z-30 w-64 rounded-md border border-foreground-800 bg-foreground-900 p-2.5">
            <label className="flex items-center justify-between gap-2">
              <span className="text-[11px] font-semibold text-foreground-100">
                Viewport synchronization
              </span>
              <input
                type="checkbox"
                checked={syncState.enabled}
                onChange={(e) => onToggleSync(e.target.checked)}
                className="h-3.5 w-3.5 accent-accent-500"
              />
            </label>
            <p className="mt-1 text-[10px] leading-relaxed text-foreground-400">
              Não é registro anatômico. Alinhamento real será responsabilidade do RetiSync.
            </p>
            <div className="mt-2 space-y-1">
              {VIEWPORT_SYNC_AXES.map((axis) => {
                const checked = syncState.axes.includes(axis.key);
                return (
                  <label
                    key={axis.key}
                    className={`flex items-center gap-2 rounded px-1.5 py-1 text-[11px] ${
                      axis.ready ? "text-foreground-200" : "cursor-not-allowed text-foreground-600"
                    }`}
                  >
                    <input
                      type="checkbox"
                      disabled={!axis.ready}
                      checked={checked}
                      onChange={() => onToggleSyncAxis(axis.key)}
                      className="h-3.5 w-3.5 accent-accent-500 disabled:opacity-40"
                    />
                    <i className={`${axis.icon}`} />
                    {axis.label}
                    {!axis.ready && <span className="ml-auto text-[9px] uppercase">coming soon</span>}
                  </label>
                );
              })}
            </div>
          </div>
        )}
      </div>

      <div className="ml-auto flex flex-wrap items-center gap-1">
        {onCompareOdOs && (
          <button
            type="button"
            onClick={onCompareOdOs}
            disabled={!canCompareOdOs}
            title={canCompareOdOs ? "Comparar OD × OS" : "Par OD/OS não disponível"}
            className="flex h-7 items-center gap-1 whitespace-nowrap rounded-md border border-foreground-800 px-2 text-[11px] font-medium text-foreground-200 hover:bg-foreground-800/60 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <i className="ri-eye-line" /> OD / OS
          </button>
        )}
        {onOpenCompare && (
          <button
            type="button"
            onClick={onOpenCompare}
            disabled={compareCount < 2}
            title={compareCount < 2 ? "Selecione 2–4 estudos na timeline" : "Abrir comparação"}
            className="flex h-7 items-center gap-1 whitespace-nowrap rounded-md bg-accent-500 px-2.5 text-[11px] font-semibold text-background-50 hover:bg-accent-600 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <i className="ri-checkbox-multiple-line" /> Compare{compareCount > 0 ? ` (${compareCount})` : ""}
          </button>
        )}
        <button
          type="button"
          onClick={onFullscreen}
          className="flex h-7 items-center gap-1 whitespace-nowrap rounded-md px-2 text-[11px] font-medium text-foreground-200 hover:bg-foreground-800/60"
          title="Tela cheia"
        >
          <i className="ri-fullscreen-line" /> Tela cheia
        </button>
      </div>
    </div>
  );
}