import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import PageHeader from "@/components/feature/PageHeader";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { useReports } from "@/hooks/useReports";
import { reportStatusMeta } from "@/lib/clinicalStatus";
import { formatDateTimePtBr } from "@/lib/clinicalIds";

const STATUS_TABS = [
  { key: "Todos", label: "Todos" },
  { key: "draft", label: "Rascunho" },
  { key: "review", label: "Aguardando Revisão" },
  { key: "signed", label: "Assinado" },
];

const PAGE_SIZE = 20;

export default function Reports() {
  const [status, setStatus] = useState("Todos");
  const [queryInput, setQueryInput] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(0);

  useEffect(() => {
    const t = setTimeout(() => {
      setQuery(queryInput);
      setPage(0);
    }, 350);
    return () => clearTimeout(t);
  }, [queryInput]);

  const { data, loading, error, reload } = useReports({
    status,
    search: query,
    page,
    pageSize: PAGE_SIZE,
  });

  const reports = data?.items ?? [];
  const total = data?.count ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="mx-auto max-w-[1400px]">
      <PageHeader
        crumbs={[{ label: "Clínico" }, { label: "Laudos" }]}
        title="Laudos"
        subtitle="Revise, edite e assine laudos clínicos"
        actions={
          <Link
            to="/patients"
            className="whitespace-nowrap rounded-md border border-background-200 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
          >
            <i className="ri-add-line mr-1.5" /> Novo laudo via prontuário
          </Link>
        }
      />

      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative flex-1 sm:max-w-sm">
          <i className="ri-search-line absolute left-3 top-1/2 -translate-y-1/2 text-sm text-foreground-400" />
          <input
            type="text"
            value={queryInput}
            onChange={(e) => setQueryInput(e.target.value)}
            placeholder="Buscar por paciente, exame ou ID…"
            className="w-full rounded-md border border-background-200 bg-background-50 py-2 pl-9 pr-3 text-sm text-foreground-900 placeholder:text-foreground-400 focus:border-primary-400 focus:outline-none"
          />
        </div>
        <div className="flex flex-wrap items-center gap-1 rounded-full border border-background-200 bg-background-50 p-1">
          {STATUS_TABS.map((s) => (
            <button
              key={s.key}
              type="button"
              onClick={() => {
                setStatus(s.key);
                setPage(0);
              }}
              className={`whitespace-nowrap rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                status === s.key ? "bg-primary-500 text-background-50" : "text-foreground-600 hover:bg-background-100"
              }`}
            >
              {s.label}
            </button>
          ))}
        </div>
      </div>

      <Card>
        {loading ? (
          <div className="space-y-3 p-5">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="h-5 animate-pulse rounded bg-background-100" />
            ))}
          </div>
        ) : error ? (
          <div className="flex flex-col items-center justify-center px-5 py-16 text-center">
            <i className="ri-error-warning-line mb-3 text-3xl text-foreground-400" />
            <p className="text-sm text-foreground-600">{error}</p>
            <button
              type="button"
              onClick={reload}
              className="mt-4 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
            >
              Tentar novamente
            </button>
          </div>
        ) : reports.length === 0 ? (
          <div className="flex flex-col items-center justify-center px-5 py-16 text-center">
            <i className="ri-file-text-line mb-3 text-3xl text-foreground-300" />
            <p className="text-sm text-foreground-600">Nenhum laudo encontrado.</p>
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[900px] text-sm">
                <thead>
                  <tr className="border-b border-background-200 text-left text-xs font-semibold uppercase tracking-wider text-foreground-400">
                    <th className="px-5 py-3">Laudo</th>
                    <th className="px-5 py-3">Paciente</th>
                    <th className="px-5 py-3">Exame</th>
                    <th className="px-5 py-3">Médico</th>
                    <th className="px-5 py-3">Status</th>
                    <th className="px-5 py-3">Atualizado</th>
                    <th className="px-5 py-3 text-right">Ações</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-background-100">
                  {reports.map((r) => {
                    const meta = reportStatusMeta(r.status);
                    return (
                      <tr key={r.id} className="transition-colors hover:bg-background-50">
                        <td className="px-5 py-3.5">
                          <p className="font-medium text-foreground-900">{r.type || "Laudo"}</p>
                          <p className="font-mono text-xs text-foreground-400">{r.id}</p>
                        </td>
                        <td className="px-5 py-3.5 text-foreground-700">{r.patient || "—"}</td>
                        <td className="px-5 py-3.5 text-foreground-600">{r.exam || "—"}</td>
                        <td className="px-5 py-3.5 text-foreground-600">{r.physician || "—"}</td>
                        <td className="px-5 py-3.5">
                          <Badge tone={meta.tone} dot>{meta.label}</Badge>
                        </td>
                        <td className="px-5 py-3.5 text-foreground-600">
                          {r.updated_at ? formatDateTimePtBr(r.updated_at) : r.updated || "—"}
                        </td>
                        <td className="px-5 py-3.5">
                          <div className="flex items-center justify-end gap-1">
                            <Link
                              to={`/reports/${r.id}`}
                              className="flex h-8 w-8 items-center justify-center rounded-md text-foreground-500 hover:bg-background-100 hover:text-primary-600"
                              aria-label="Editar laudo"
                            >
                              <i className="ri-edit-line text-lg" />
                            </Link>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <div className="flex items-center justify-between border-t border-background-200 px-5 py-3">
              <span className="text-xs text-foreground-500">
                Página {page + 1} de {totalPages} · {total} registro{total === 1 ? "" : "s"}
              </span>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  disabled={page === 0}
                  onClick={() => setPage((p) => Math.max(0, p - 1))}
                  className="flex h-8 w-8 items-center justify-center rounded-md border border-background-200 text-foreground-500 hover:bg-background-100 disabled:opacity-40"
                >
                  <i className="ri-arrow-left-s-line" />
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages - 1}
                  onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                  className="flex h-8 w-8 items-center justify-center rounded-md border border-background-200 text-foreground-500 hover:bg-background-100 disabled:opacity-40"
                >
                  <i className="ri-arrow-right-s-line" />
                </button>
              </div>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}