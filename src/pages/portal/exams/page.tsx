import { useState } from "react";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { portalExams } from "@/mocks/patientPortal";

export default function PortalExams() {
  const [filter, setFilter] = useState("Todos");

  const modalities = ["Todos", "OCT", "Retinografia", "Campo Visual", "Angiografia"];
  const filtered = portalExams.filter((e) => filter === "Todos" || e.modality === filter);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-heading text-2xl font-bold text-foreground-950">Meus Exames</h1>
        <p className="mt-1 text-sm text-foreground-500">Acompanhe todos os exames realizados na clínica.</p>
      </div>

      <div className="flex flex-wrap items-center gap-1 rounded-full border border-background-200 bg-background-50 p-1">
        {modalities.map((m) => (
          <button
            key={m}
            type="button"
            onClick={() => setFilter(m)}
            className={`whitespace-nowrap rounded-full px-3 py-1.5 text-xs font-medium ${
              filter === m ? "bg-primary-500 text-background-50" : "text-foreground-600 hover:bg-background-100"
            }`}
          >
            {m}
          </button>
        ))}
      </div>

      <Card>
        <ul className="divide-y divide-background-100">
          {filtered.map((e) => (
            <li key={e.id} className="flex items-center gap-4 px-5 py-4">
              <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-background-100 text-foreground-500">
                <i className="ri-scan-2-line text-xl" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-foreground-900">{e.type}</p>
                <p className="text-xs text-foreground-500">{e.date} · {e.eye}</p>
              </div>
              <Badge tone="secondary">{e.modality}</Badge>
              <Badge tone={e.status === "Concluído" ? "success" : "warning"}>{e.status}</Badge>
            </li>
          ))}
        </ul>
        {filtered.length === 0 && (
          <div className="py-10 text-center text-sm text-foreground-500">Nenhum exame encontrado.</div>
        )}
      </Card>
    </div>
  );
}