import { Link } from "react-router-dom";
import PageHeader from "@/components/feature/PageHeader";
import Card from "@/components/base/Card";
import { useWorkQueue } from "@/hooks/useWorkQueue";
import { formatDateTimePtBr } from "@/lib/clinicalIds";

export default function WorkQueue() {
  const { data, loading, error, reload } = useWorkQueue();

  const categories = data?.categories ?? [];
  const counters = data?.counters;
  const total = data?.total ?? 0;

  return (
    <div className="mx-auto max-w-[1200px]">
      <PageHeader
        crumbs={[{ label: "Clínico" }, { label: "Fila de Trabalho" }]}
        title="Fila de Trabalho"
        subtitle="Itens acionáveis derivados do núcleo clínico"
        actions={
          <button
            type="button"
            onClick={reload}
            className="whitespace-nowrap rounded-md border border-background-200 bg-background-50 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
          >
            <i className="ri-refresh-line mr-1.5" /> Atualizar
          </button>
        }
      />

      {/* Contadores reais */}
      {counters && (
        <div className="mb-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {categories.map((c) => (
            <div key={c.key} className="rounded-lg border border-background-200 bg-background-50 p-3.5">
              <div className="flex items-center gap-2">
                <span className={`flex h-8 w-8 items-center justify-center rounded-md ${c.tone}`}>
                  <i className={`${c.icon} text-base`} />
                </span>
                <span className="text-2xl font-bold text-foreground-950">{counters[c.key]}</span>
              </div>
              <p className="mt-2 text-xs font-medium text-foreground-600">{c.label}</p>
            </div>
          ))}
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center py-24">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-primary-300 border-t-primary-600" />
        </div>
      ) : error ? (
        <div className="flex flex-col items-center justify-center py-24 text-center">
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
      ) : total === 0 ? (
        <div className="flex flex-col items-center justify-center py-24 text-center">
          <i className="ri-check-double-line mb-3 text-3xl text-foreground-400" />
          <p className="text-sm text-foreground-500">Nenhum item pendente. Tudo em dia!</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {categories
            .filter((c) => c.items.length > 0)
            .map((group) => (
              <Card key={group.key}>
                <div className="flex items-center gap-2 border-b border-background-200 px-5 py-3">
                  <span className={`flex h-8 w-8 items-center justify-center rounded-md ${group.tone}`}>
                    <i className={`${group.icon} text-base`} />
                  </span>
                  <div className="min-w-0">
                    <h3 className="text-sm font-semibold text-foreground-950">{group.label}</h3>
                    <p className="truncate text-[11px] text-foreground-400">{group.description}</p>
                  </div>
                  <span className="ml-auto rounded-full bg-background-100 px-2 py-0.5 text-xs font-semibold text-foreground-600">
                    {group.items.length}
                  </span>
                </div>
                <ul className="divide-y divide-background-100">
                  {group.items.map((item) => (
                    <li key={`${group.key}-${item.id}`} className="flex items-center gap-3 px-5 py-3">
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium text-foreground-900">{item.patient}</p>
                        <p className="truncate text-xs text-foreground-500">
                          {item.detail} · {item.modality}
                        </p>
                      </div>
                      <span className="shrink-0 text-[11px] text-foreground-400">
                        {formatDateTimePtBr(item.createdAt)}
                      </span>
                      <Link
                        to={item.to}
                        className="whitespace-nowrap rounded-md bg-primary-500 px-3 py-1.5 text-xs font-semibold text-background-50 hover:bg-primary-600"
                      >
                        {item.action}
                      </Link>
                    </li>
                  ))}
                </ul>
              </Card>
            ))}
        </div>
      )}
    </div>
  );
}