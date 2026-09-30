import { useMemo, useState } from "react";
import Card, { CardHeader } from "@/components/base/Card";
import { timelineMeta } from "@/lib/clinicalStatus";
import { formatDateTimePtBr } from "@/lib/clinicalIds";
import type { TimelineEvent } from "@/types/clinical";

interface TimelineProps {
  events: TimelineEvent[];
  loading: boolean;
  error: string | null;
}

export default function Timeline({ events, loading, error }: TimelineProps) {
  const [activeGroups, setActiveGroups] = useState<string[]>([]);

  const groups = useMemo(
    () => Array.from(new Set(events.map((e) => timelineMeta(e.event_type ?? e.type).group))),
    [events]
  );

  const filtered = useMemo(() => {
    if (activeGroups.length === 0) return events;
    return events.filter((e) => activeGroups.includes(timelineMeta(e.event_type ?? e.type).group));
  }, [events, activeGroups]);

  const years = useMemo(() => {
    const set = new Set(
      filtered.map((e) => new Date(e.occurred_at).getFullYear())
    );
    return Array.from(set).sort((a, b) => b - a);
  }, [filtered]);

  function toggleGroup(g: string) {
    setActiveGroups((prev) => (prev.includes(g) ? prev.filter((x) => x !== g) : [...prev, g]));
  }

  return (
    <Card>
      <CardHeader
        title="Linha do Tempo Clínica"
        subtitle="Histórico longitudinal de eventos"
        action={
          activeGroups.length > 0 ? (
            <button
              type="button"
              onClick={() => setActiveGroups([])}
              className="whitespace-nowrap text-xs font-medium text-foreground-500 hover:text-primary-600"
            >
              Limpar filtros
            </button>
          ) : undefined
        }
      />

      {groups.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 border-b border-background-100 px-5 py-3">
          {groups.map((g) => {
            const active = activeGroups.includes(g);
            return (
              <button
                key={g}
                type="button"
                onClick={() => toggleGroup(g)}
                className={`whitespace-nowrap rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                  active
                    ? "border-primary-500 bg-primary-50 text-primary-700"
                    : "border-background-200 text-foreground-600 hover:bg-background-100"
                }`}
              >
                {g}
              </button>
            );
          })}
        </div>
      )}

      <div className="px-5 py-5">
        {loading ? (
          <div className="space-y-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="ml-4 h-14 animate-pulse rounded-lg bg-background-100" />
            ))}
          </div>
        ) : error ? (
          <p className="py-8 text-center text-sm text-rose-600">{error}</p>
        ) : filtered.length === 0 ? (
          <div className="py-8 text-center">
            <i className="ri-time-line mb-2 text-3xl text-foreground-300" />
            <p className="text-sm text-foreground-500">Nenhum evento clínico registrado.</p>
          </div>
        ) : (
          years.map((year) => {
            const yearEvents = filtered.filter(
              (e) => new Date(e.occurred_at).getFullYear() === year
            );
            return (
              <div key={year} className="relative">
                <div className="flex items-center gap-3 pb-3">
                  <span className="flex h-8 items-center gap-2 rounded-full bg-primary-500 px-3 text-xs font-bold text-background-50">
                    {year}
                  </span>
                  <span className="h-px flex-1 bg-background-200" />
                  <span className="text-[11px] font-medium text-foreground-400">
                    {yearEvents.length} evento{yearEvents.length !== 1 ? "s" : ""}
                  </span>
                </div>

                <div className="ml-4 space-y-0 border-l border-background-200 pl-6 pb-2">
                  {yearEvents.map((e) => {
                    const cfg = timelineMeta(e.event_type ?? e.type);
                    return (
                      <div key={e.id} className="group relative pb-3 last:pb-0">
                        <span
                          className={`absolute -left-[31px] top-0.5 flex h-6 w-6 items-center justify-center rounded-full ring-4 ring-background-50 ${cfg.tone}`}
                        >
                          <i className={`${cfg.icon} text-xs`} />
                        </span>
                        <div className="flex flex-wrap items-start justify-between gap-2 rounded-lg border border-transparent px-2 py-1.5 transition-colors group-hover:border-background-200 group-hover:bg-background-50">
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <p className="text-sm font-semibold text-foreground-900">{e.title}</p>
                              {e.eye && (
                                <span className="rounded bg-background-100 px-1.5 py-0.5 text-[10px] font-semibold text-foreground-500">
                                  {e.eye}
                                </span>
                              )}
                            </div>
                            {e.description && (
                              <p className="mt-0.5 text-xs text-foreground-500">{e.description}</p>
                            )}
                            <p className="mt-1 text-[11px] text-foreground-400">
                              {e.physician ? `${e.physician} · ` : ""}
                              {formatDateTimePtBr(e.occurred_at)}
                            </p>
                          </div>
                          <span className="rounded bg-background-100 px-2 py-0.5 text-[10px] font-semibold text-foreground-500">
                            {cfg.label}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            );
          })
        )}
      </div>
    </Card>
  );
}