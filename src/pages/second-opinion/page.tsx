import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import PageHeader from "@/components/feature/PageHeader";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { secondOpinions, type SecondOpinionStatus } from "@/mocks/secondOpinions";

const statusTone: Record<SecondOpinionStatus, "warning" | "accent" | "secondary" | "success" | "neutral"> = {
  "Aguardando Consentimento": "warning",
  "Aguardando Especialista": "accent",
  "Em Análise": "secondary",
  "Parecer Emitido": "success",
  "Concluído": "neutral",
};

function formatCurrency(v: number) {
  return v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

const currentSpecialist = "Dr. Eduardo Vasconcelos";

export default function SecondOpinion() {
  const [tab, setTab] = useState<"enviadas" | "recebidas">("enviadas");
  const [detail, setDetail] = useState<string | null>(null);
  const [parecer, setParecer] = useState("");
  const [emitted, setEmitted] = useState<string | null>(null);

  const received = useMemo(
    () => secondOpinions.filter((s) => s.specialist === currentSpecialist),
    []
  );

  const list = tab === "enviadas" ? secondOpinions : received;
  const active = list.find((s) => s.id === detail);

  function emitParecer(id: string) {
    setEmitted(id);
    setTimeout(() => {
      setDetail(null);
      setEmitted(null);
      setParecer("");
    }, 1500);
  }

  return (
    <div className="mx-auto max-w-[1400px]">
      <PageHeader
        crumbs={[{ label: "Clínico" }, { label: "Segunda Opinião" }]}
        title="Segunda Opinião"
        subtitle="Fluxo de segunda opinião remunerada entre médicos e especialistas"
        actions={
          <Link
            to="/second-opinion/request/PT-2087"
            className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
          >
            <i className="ri-add-line mr-1.5" /> Nova Solicitação
          </Link>
        }
      />

      {/* Abas */}
      <div className="mb-4 flex items-center gap-1 rounded-full border border-background-200 bg-background-50 p-1">
        {([
          ["enviadas", "Solicitações Enviadas"],
          ["recebidas", "Solicitações Recebidas"],
        ] as const).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={`whitespace-nowrap rounded-full px-4 py-1.5 text-sm font-medium ${
              tab === key ? "bg-primary-500 text-background-50" : "text-foreground-600 hover:bg-background-100"
            }`}
          >
            {label}
            {key === "recebidas" && (
              <span className={`ml-1.5 rounded-full px-1.5 text-[11px] font-semibold ${tab === key ? "bg-background-50/25" : "bg-background-100 text-foreground-500"}`}>
                {received.length}
              </span>
            )}
          </button>
        ))}
      </div>

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[1000px] text-sm">
            <thead>
              <tr className="border-b border-background-200 text-left text-xs font-semibold uppercase tracking-wider text-foreground-400">
                <th className="px-5 py-3">Paciente</th>
                <th className="px-5 py-3">Exames enviados</th>
                <th className="px-5 py-3">Médico solicitante</th>
                <th className="px-5 py-3">Especialista</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Valor</th>
                <th className="px-5 py-3">Data</th>
                <th className="px-5 py-3 text-right">Ações</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-background-100">
              {list.map((s) => (
                <tr key={s.id} className="transition-colors hover:bg-background-50">
                  <td className="px-5 py-3.5 font-medium text-foreground-900">{s.patient}</td>
                  <td className="px-5 py-3.5">
                    <span className="text-foreground-600">{s.exams[0]}</span>
                    {s.exams.length > 1 && (
                      <span className="text-xs text-foreground-400"> +{s.exams.length - 1}</span>
                    )}
                  </td>
                  <td className="px-5 py-3.5 text-foreground-600">{s.requestingPhysician}</td>
                  <td className="px-5 py-3.5 text-foreground-600">{s.specialist}</td>
                  <td className="px-5 py-3.5">
                    <Badge tone={statusTone[s.status]} dot>{s.status}</Badge>
                  </td>
                  <td className="px-5 py-3.5 font-semibold text-foreground-900">{formatCurrency(s.value)}</td>
                  <td className="px-5 py-3.5 text-foreground-600">{s.date}</td>
                  <td className="px-5 py-3.5">
                    <div className="flex items-center justify-end gap-1">
                      <button
                        type="button"
                        onClick={() => { setDetail(s.id); setParecer(s.parecer ?? ""); }}
                        className="flex h-8 w-8 items-center justify-center rounded-md text-foreground-500 hover:bg-background-100 hover:text-primary-600"
                        aria-label="Ver detalhes"
                      >
                        <i className="ri-eye-line text-lg" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {list.length === 0 && (
          <div className="py-12 text-center text-sm text-foreground-500">Nenhuma solicitação encontrada.</div>
        )}
      </Card>

      {/* Painel de detalhe */}
      {active && (
        <div className="fixed inset-0 z-50">
          <div className="absolute inset-0 bg-foreground-950/40" onClick={() => setDetail(null)} />
          <div className="absolute right-0 top-0 flex h-full w-full max-w-lg flex-col bg-background-50 shadow-lg">
            <div className="flex items-center justify-between border-b border-background-200 px-5 py-4">
              <div>
                <h3 className="text-base font-bold text-foreground-950">Solicitação {active.id}</h3>
                <p className="mt-0.5 text-xs text-foreground-500">{active.patient}</p>
              </div>
              <button type="button" onClick={() => setDetail(null)} className="flex h-8 w-8 items-center justify-center rounded-md text-foreground-500 hover:bg-background-100">
                <i className="ri-close-line text-lg" />
              </button>
            </div>

            <div className="flex-1 space-y-5 overflow-y-auto p-5">
              <div className="flex items-center justify-between">
                <Badge tone={statusTone[active.status]} dot>{active.status}</Badge>
                <span className="text-xs text-foreground-400">{active.date}</span>
              </div>

              <div>
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-foreground-400">Exames compartilhados</p>
                <ul className="space-y-1.5">
                  {active.exams.map((e) => (
                    <li key={e} className="flex items-center gap-2 rounded-md bg-background-100 px-3 py-2 text-sm text-foreground-700">
                      <i className="ri-image-2-line text-foreground-400" /> {e}
                    </li>
                  ))}
                </ul>
              </div>

              <div className="grid grid-cols-2 gap-3 text-sm">
                <div className="rounded-md border border-background-200 p-3">
                  <p className="text-xs text-foreground-500">Médico solicitante</p>
                  <p className="mt-0.5 font-medium text-foreground-900">{active.requestingPhysician}</p>
                </div>
                <div className="rounded-md border border-background-200 p-3">
                  <p className="text-xs text-foreground-500">Especialista</p>
                  <p className="mt-0.5 font-medium text-foreground-900">{active.specialist}</p>
                </div>
              </div>

              {active.consentExpiry && (
                <p className="rounded-md bg-background-100 p-3 text-xs text-foreground-500">
                  <i className="ri-shield-check-line mr-1" /> Consentimento válido até {active.consentExpiry}.
                </p>
              )}

              {/* Financeiro */}
              <div className="rounded-lg border border-background-200 bg-background-50 p-4">
                <p className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-foreground-400">Resumo financeiro</p>
                <div className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="text-foreground-500">Valor da segunda opinião</span>
                    <span className="font-semibold text-foreground-900">{formatCurrency(active.value)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-foreground-500">Retenção da plataforma ({active.platformFeePct}%)</span>
                    <span className="text-foreground-600">- {formatCurrency((active.value * active.platformFeePct) / 100)}</span>
                  </div>
                  <div className="flex justify-between border-t border-background-200 pt-2">
                    <span className="font-medium text-foreground-700">Valor líquido ao especialista</span>
                    <span className="font-bold text-primary-700">
                      {formatCurrency(active.value - (active.value * active.platformFeePct) / 100)}
                    </span>
                  </div>
                </div>
              </div>

              {/* Parecer (visão especialista) */}
              {tab === "recebidas" && (
                <div>
                  <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-foreground-400">Parecer</p>
                  <textarea
                    value={parecer}
                    onChange={(e) => setParecer(e.target.value)}
                    rows={6}
                    maxLength={500}
                    placeholder="Escreva seu parecer técnico…"
                    className="w-full resize-none rounded-md border border-background-200 bg-background-50 p-3 text-sm leading-relaxed text-foreground-900 focus:border-primary-400 focus:outline-none"
                  />
                  <p className="mt-1 text-right text-[11px] text-foreground-400">{parecer.length}/500 caracteres</p>
                </div>
              )}

              {active.parecer && tab === "enviadas" && (
                <div className="rounded-md border border-accent-200 bg-accent-50/60 p-4">
                  <p className="mb-1 text-xs font-semibold text-accent-700">Parecer do especialista</p>
                  <p className="text-sm leading-relaxed text-foreground-700">{active.parecer}</p>
                </div>
              )}
            </div>

            <div className="flex items-center justify-end gap-2 border-t border-background-200 px-5 py-4">
              {emitted === active.id && (
                <span className="mr-auto flex items-center gap-1.5 text-sm text-emerald-600">
                  <i className="ri-checkbox-circle-line" /> Parecer emitido
                </span>
              )}
              {tab === "recebidas" && active.status === "Em Análise" && (
                <button
                  type="button"
                  onClick={() => emitParecer(active.id)}
                  className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
                >
                  <i className="ri-send-plane-line mr-1.5" /> Emitir parecer
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}