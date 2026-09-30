import { useState } from "react";
import PageHeader from "@/components/feature/PageHeader";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { partnerDoctors, type PartnerDoctor } from "@/mocks/partnerDoctors";

const statusTone: Record<PartnerDoctor["status"], "success" | "secondary" | "warning"> = {
  Ativo: "success",
  Inativo: "secondary",
  Pendente: "warning",
};

export default function PartnerDoctors() {
  const [query, setQuery] = useState("");

  const filtered = partnerDoctors.filter(
    (d) =>
      !query ||
      d.name.toLowerCase().includes(query.toLowerCase()) ||
      d.clinic.toLowerCase().includes(query.toLowerCase()) ||
      d.city.toLowerCase().includes(query.toLowerCase())
  );

  const totalReferred = partnerDoctors.reduce((sum, d) => sum + d.referredPatients, 0);
  const totalPending = partnerDoctors.reduce((sum, d) => sum + d.pendingReports, 0);

  return (
    <div className="mx-auto max-w-[1400px]">
      <PageHeader
        crumbs={[{ label: "Clínico" }, { label: "Médicos Parceiros" }]}
        title="Médicos Parceiros"
        subtitle="Médicos que encaminham pacientes e solicitam laudos"
        actions={
          <button className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600">
            <i className="ri-user-add-line mr-1.5" /> Novo Parceiro
          </button>
        }
      />

      {/* Resumo */}
      <div className="mb-5 grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          { label: "Parceiros ativos", value: partnerDoctors.filter((d) => d.status === "Ativo").length, icon: "ri-team-line", tone: "text-primary-600" },
          { label: "Pacientes encaminhados", value: totalReferred, icon: "ri-user-heart-line", tone: "text-accent-600" },
          { label: "Laudos pendentes", value: totalPending, icon: "ri-file-warning-line", tone: "text-secondary-600" },
          { label: "Total de parceiros", value: partnerDoctors.length, icon: "ri-group-line", tone: "text-foreground-500" },
        ].map((s) => (
          <Card key={s.label} className="!p-4">
            <div className="flex items-center gap-3">
              <span className="flex h-10 w-10 items-center justify-center rounded-md bg-background-100">
                <i className={`${s.icon} text-lg ${s.tone}`} />
              </span>
              <div>
                <p className="text-2xl font-bold text-foreground-950">{s.value}</p>
                <p className="text-xs text-foreground-500">{s.label}</p>
              </div>
            </div>
          </Card>
        ))}
      </div>

      {/* Busca */}
      <div className="relative mb-4 max-w-sm">
        <i className="ri-search-line absolute left-3 top-1/2 -translate-y-1/2 text-sm text-foreground-400" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Buscar por nome, clínica ou cidade…"
          className="w-full rounded-md border border-background-200 bg-background-50 py-2 pl-9 pr-3 text-sm text-foreground-900 placeholder:text-foreground-400 focus:border-primary-400 focus:outline-none"
        />
      </div>

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[900px] text-sm">
            <thead>
              <tr className="border-b border-background-200 text-left text-xs font-semibold uppercase tracking-wider text-foreground-400">
                <th className="px-5 py-3">Médico</th>
                <th className="px-5 py-3">Especialidade</th>
                <th className="px-5 py-3">Clínica</th>
                <th className="px-5 py-3">Cidade</th>
                <th className="px-5 py-3">Encaminhados</th>
                <th className="px-5 py-3">Laudos Pendentes</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3 text-right">Ações</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-background-100">
              {filtered.map((d) => (
                <tr key={d.id} className="transition-colors hover:bg-background-50">
                  <td className="px-5 py-3.5">
                    <div className="flex items-center gap-3">
                      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary-100 text-xs font-bold text-primary-700">
                        {d.name.replace("Dr. ", "").replace("Dra. ", "").split(" ").map((n) => n[0]).slice(0, 2).join("")}
                      </span>
                      <div>
                        <p className="font-medium text-foreground-900">{d.name}</p>
                        <p className="font-mono text-xs text-foreground-400">{d.crm}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-5 py-3.5 text-foreground-600">{d.specialty}</td>
                  <td className="px-5 py-3.5 text-foreground-600">{d.clinic}</td>
                  <td className="px-5 py-3.5 text-foreground-600">{d.city}</td>
                  <td className="px-5 py-3.5">
                    <span className="font-semibold text-foreground-900">{d.referredPatients}</span>
                  </td>
                  <td className="px-5 py-3.5">
                    {d.pendingReports > 0 ? (
                      <Badge tone="warning">{d.pendingReports}</Badge>
                    ) : (
                      <span className="text-foreground-400">—</span>
                    )}
                  </td>
                  <td className="px-5 py-3.5">
                    <Badge tone={statusTone[d.status]} dot>{d.status}</Badge>
                  </td>
                  <td className="px-5 py-3.5">
                    <div className="flex items-center justify-end gap-1">
                      <button className="flex h-8 w-8 items-center justify-center rounded-md text-foreground-500 hover:bg-background-100 hover:text-primary-600" aria-label="Editar parceiro">
                        <i className="ri-edit-line text-lg" />
                      </button>
                      <button className="flex h-8 w-8 items-center justify-center rounded-md text-foreground-500 hover:bg-background-100 hover:text-primary-600" aria-label="Ver pacientes">
                        <i className="ri-user-heart-line text-lg" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {filtered.length === 0 && (
          <div className="py-12 text-center">
            <p className="text-sm text-foreground-500">Nenhum médico parceiro encontrado.</p>
          </div>
        )}
      </Card>
    </div>
  );
}