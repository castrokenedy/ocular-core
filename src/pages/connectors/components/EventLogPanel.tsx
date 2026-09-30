import { useMemo, useState } from "react";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { useEventLog } from "@/hooks/useConnectors";
import { formatDateTimePtBr } from "@/lib/clinicalIds";
import type { EventLogEntry } from "@/types/connector";

const groupIcon: Record<string, string> = {
  connector: "ri-router-line",
  ingestion: "ri-download-cloud-2-line",
  processing: "ri-stack-line",
};

function iconFor(type: string): string {
  const prefix = type.split(".")[0];
  return groupIcon[prefix] ?? "ri-record-circle-line";
}

export default function EventLogPanel() {
  const { data, loading, error, reload } = useEventLog();
  const [filter, setFilter] = useState("all");
  const [expanded, setExpanded] = useState<string | null>(null);

  const events = data ?? [];
  const types = useMemo(
    () => Array.from(new Set(events.map((e) => e.event_type))).sort(),
    [events]
  );
  const visible = filter === "all" ? events : events.filter((e) => e.event_type === filter);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-foreground-500">
          Trilha de eventos append-only (<code className="font-mono text-xs">event_log</code>) — observabilidade e auditoria.
        </p>
        <select
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-700 focus:border-primary-400 focus:outline-none"
        >
          <option value="all">Todos os eventos</option>
          {types.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </div>

      <Card>
        {loading ? (
          <div className="space-y-2 p-5">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="h-12 animate-pulse rounded-md bg-background-100" />
            ))}
          </div>
        ) : error ? (
          <div className="flex flex-col items-center px-5 py-14 text-center">
            <p className="text-sm text-foreground-600">{error}</p>
            <button
              type="button"
              onClick={reload}
              className="mt-3 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
            >
              Tentar novamente
            </button>
          </div>
        ) : visible.length === 0 ? (
          <div className="flex flex-col items-center px-5 py-14 text-center">
            <i className="ri-list-check-2 mb-3 text-3xl text-foreground-300" />
            <p className="text-sm text-foreground-600">Nenhum evento registrado.</p>
          </div>
        ) : (
          <ul className="divide-y divide-background-100">
            {visible.map((e: EventLogEntry) => {
              const isOpen = expanded === e.id;
              const hasPayload = e.payload && Object.keys(e.payload).length > 0;
              return (
                <li key={e.id} className="px-5 py-3">
                  <button
                    type="button"
                    onClick={() => setExpanded(isOpen ? null : e.id)}
                    className="flex w-full items-center gap-3 text-left"
                  >
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-background-100 text-foreground-500">
                      <i className={`${iconFor(e.event_type)} text-sm`} />
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs font-semibold text-foreground-800">
                          {e.event_type}
                        </span>
                        {e.aggregate_type && <Badge tone="secondary">{e.aggregate_type}</Badge>}
                      </div>
                      <p className="mt-0.5 truncate text-[11px] text-foreground-400">
                        {e.aggregate_id ? `${e.aggregate_id} · ` : ""}
                        {formatDateTimePtBr(e.occurred_at)}
                      </p>
                    </div>
                    {hasPayload && (
                      <i
                        className={`ri-arrow-down-s-line shrink-0 text-foreground-400 transition-transform ${
                          isOpen ? "rotate-180" : ""
                        }`}
                      />
                    )}
                  </button>
                  {isOpen && hasPayload && (
                    <pre className="mt-2 overflow-x-auto rounded-md bg-background-100 px-3 py-2 font-mono text-[11px] text-foreground-700">
                      {JSON.stringify(e.payload, null, 2)}
                    </pre>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </Card>
    </div>
  );
}