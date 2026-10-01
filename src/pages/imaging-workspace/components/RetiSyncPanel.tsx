import { RETISYNC_DISCLAIMER, RETISYNC_MODES } from "@/lib/viewerWorkspaces";
import type { RetiSyncMode } from "@/types/imaging";

interface RetiSyncPanelProps {
  mode: RetiSyncMode;
  onModeChange: (mode: RetiSyncMode) => void;
}

/**
 * Painel RetiSync dentro do Compare Workspace.
 * Apenas "Side by Side" está disponível nesta fundação; os demais modos são
 * placeholders honestos (disabled / coming soon). Nenhum processamento real.
 */
export default function RetiSyncPanel({ mode, onModeChange }: RetiSyncPanelProps) {
  return (
    <aside className="hidden w-60 shrink-0 flex-col border-r border-foreground-800/70 bg-foreground-900 md:flex">
      <div className="flex items-center gap-2 border-b border-foreground-800/70 px-3 py-2.5">
        <span className="flex h-6 w-6 items-center justify-center rounded-md bg-accent-500/20 text-accent-300">
          <i className="ri-time-line text-sm" />
        </span>
        <div className="leading-tight">
          <p className="text-xs font-bold text-foreground-100">RetiSync</p>
          <p className="text-[9px] uppercase tracking-wider text-foreground-500">
            Temporal comparison
          </p>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-2 py-2.5">
        <p className="px-1 pb-1.5 text-[9px] font-semibold uppercase tracking-wider text-foreground-500">
          Modos
        </p>
        <ul className="space-y-1">
          {RETISYNC_MODES.map((m) => {
            const active = mode === m.key;
            if (!m.ready) {
              return (
                <li key={m.key}>
                  <div
                    title={m.description}
                    aria-disabled="true"
                    className="flex cursor-not-allowed items-center gap-2 rounded-md px-2 py-1.5 text-[11px] text-foreground-600"
                  >
                    <i className={m.icon} />
                    <span className="whitespace-nowrap">{m.label}</span>
                    <span className="ml-auto rounded-full bg-foreground-800 px-1.5 py-0.5 text-[8px] font-semibold uppercase tracking-wide text-foreground-500">
                      soon
                    </span>
                  </div>
                </li>
              );
            }
            return (
              <li key={m.key}>
                <button
                  type="button"
                  onClick={() => onModeChange(m.key)}
                  title={m.description}
                  aria-pressed={active}
                  className={`flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-[11px] font-medium transition-colors ${
                    active
                      ? "bg-accent-500 text-background-50"
                      : "text-foreground-200 hover:bg-foreground-800/60"
                  }`}
                >
                  <i className={m.icon} />
                  <span className="whitespace-nowrap">{m.label}</span>
                </button>
              </li>
            );
          })}
        </ul>

        <div className="mt-3 rounded-md border border-foreground-800 bg-foreground-950/60 px-2.5 py-2">
          <p className="text-[10px] leading-relaxed text-foreground-400">{RETISYNC_DISCLAIMER}</p>
        </div>
      </div>
    </aside>
  );
}