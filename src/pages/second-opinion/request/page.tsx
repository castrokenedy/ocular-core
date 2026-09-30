import { useState } from "react";
import { useNavigate } from "react-router-dom";
import PageHeader from "@/components/feature/PageHeader";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { patientExams } from "@/mocks/exams";
import { patientReports } from "@/mocks/patientClinical";
import { specialists, type Specialist } from "@/mocks/secondOpinions";

const steps = ["Selecionar", "Consentimento", "Especialista", "Confirmação"];

function formatCurrency(v: number) {
  return v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

export default function SecondOpinionRequest() {
  const navigate = useNavigate();

  const [step, setStep] = useState(0);
  const [selectedItems, setSelectedItems] = useState<string[]>([]);
  const [consent, setConsent] = useState(false);
  const [expiry, setExpiry] = useState("30 dias");
  const [chosenSpecialist, setChosenSpecialist] = useState<Specialist>(specialists[0]);
  const [payer, setPayer] = useState<"clinica" | "paciente">("clinica");
  const [done, setDone] = useState(false);

  const shareableItems = [
    ...patientExams.map((e) => ({ id: e.id, label: `${e.type} — ${e.eye} (${e.date})`, kind: "Exame" })),
    ...patientReports.map((r) => ({ id: `R-${r.id}`, label: `${r.exam} — laudo (${r.date})`, kind: "Laudo" })),
  ];

  function toggleItem(id: string) {
    setSelectedItems((prev) => (prev.includes(id) ? prev.filter((i) => i !== id) : [...prev, id]));
  }

  function canNext() {
    if (step === 0) return selectedItems.length > 0;
    if (step === 1) return consent;
    return true;
  }

  function confirm() {
    setDone(true);
    setTimeout(() => navigate("/second-opinion"), 1800);
  }

  return (
    <div className="mx-auto max-w-[1000px]">
      <PageHeader
        crumbs={[{ label: "Clínico" }, { label: "Segunda Opinião", to: "/second-opinion" }, { label: "Nova Solicitação" }]}
        title="Solicitar Segunda Opinião"
        subtitle="Maria Oliveira — selecione o que será compartilhado e confirme o envio"
      />

      {/* Stepper */}
      <div className="mb-6 flex items-center gap-2">
        {steps.map((s, i) => (
          <div key={s} className="flex flex-1 items-center gap-2">
            <div className="flex items-center gap-2">
              <span
                className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-semibold ${
                  i < step ? "bg-emerald-500 text-background-50" : i === step ? "bg-primary-500 text-background-50" : "bg-background-200 text-foreground-400"
                }`}
              >
                {i < step ? <i className="ri-check-line" /> : i + 1}
              </span>
              <span className={`whitespace-nowrap text-xs font-medium ${i === step ? "text-foreground-900" : "text-foreground-400"}`}>
                {s}
              </span>
            </div>
            {i < steps.length - 1 && <span className="h-px flex-1 bg-background-200" />}
          </div>
        ))}
      </div>

      {done ? (
        <Card className="p-12 text-center">
          <i className="ri-checkbox-circle-line text-4xl text-emerald-500" />
          <h2 className="mt-3 font-heading text-lg font-bold text-foreground-950">Solicitação enviada</h2>
          <p className="mt-1 text-sm text-foreground-500">A solicitação de segunda opinião foi registrada com sucesso.</p>
        </Card>
      ) : (
        <Card className="p-6">
          {/* Passo 1 */}
          {step === 0 && (
            <div>
              <h3 className="text-sm font-semibold text-foreground-950">O que você deseja compartilhar?</h3>
              <p className="mt-1 text-xs text-foreground-500">Marque os exames, imagens e laudos que serão enviados ao especialista.</p>
              <div className="mt-4 space-y-2">
                {shareableItems.map((item) => {
                  const checked = selectedItems.includes(item.id);
                  return (
                    <label
                      key={item.id}
                      className={`flex cursor-pointer items-center gap-3 rounded-md border p-3 transition-colors ${
                        checked ? "border-primary-300 bg-primary-50/50" : "border-background-200 hover:bg-background-50"
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleItem(item.id)}
                        className="h-4 w-4 rounded border-background-300 text-primary-500 focus:ring-primary-400"
                      />
                      <span className="flex-1 text-sm text-foreground-700">{item.label}</span>
                      <Badge tone={item.kind === "Exame" ? "secondary" : "accent"}>{item.kind}</Badge>
                    </label>
                  );
                })}
              </div>
              <p className="mt-3 text-xs text-foreground-400">{selectedItems.length} item(ns) selecionado(s).</p>
            </div>
          )}

          {/* Passo 2 */}
          {step === 1 && (
            <div>
              <h3 className="text-sm font-semibold text-foreground-950">Consentimento do paciente</h3>
              <p className="mt-1 text-xs text-foreground-500">
                O compartilhamento dos dados exige autorização expressa do paciente.
              </p>
              <div className="mt-4 space-y-4">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-foreground-600">Prazo de validade do compartilhamento</label>
                  <select
                    value={expiry}
                    onChange={(e) => setExpiry(e.target.value)}
                    className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
                  >
                    <option>7 dias</option>
                    <option>15 dias</option>
                    <option>30 dias</option>
                    <option>60 dias</option>
                  </select>
                </div>
                <label className="flex items-start gap-3 rounded-md border border-background-200 bg-background-50 p-4 text-sm text-foreground-700">
                  <input
                    type="checkbox"
                    checked={consent}
                    onChange={(e) => setConsent(e.target.checked)}
                    className="mt-0.5 h-4 w-4 rounded border-background-300 text-primary-500 focus:ring-primary-400"
                  />
                  <span>
                    O paciente autoriza o compartilhamento dos exames e laudos selecionados com o especialista indicado,
                    pelo prazo de <strong>{expiry}</strong>, exclusivamente para fins de segunda opinião médica.
                  </span>
                </label>
              </div>
            </div>
          )}

          {/* Passo 3 */}
          {step === 2 && (
            <div>
              <h3 className="text-sm font-semibold text-foreground-950">Selecione o especialista</h3>
              <p className="mt-1 text-xs text-foreground-500">Sugestões com base na especialidade necessária. Você pode escolher manualmente.</p>
              <div className="mt-4 space-y-3">
                {specialists.map((sp) => {
                  const active = chosenSpecialist.id === sp.id;
                  return (
                    <button
                      key={sp.id}
                      type="button"
                      onClick={() => setChosenSpecialist(sp)}
                      className={`flex w-full items-center gap-4 rounded-lg border p-4 text-left transition-colors ${
                        active ? "border-primary-400 bg-primary-50/50" : "border-background-200 hover:bg-background-50"
                      }`}
                    >
                      <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-primary-100 text-sm font-bold text-primary-700">
                        {sp.name.replace("Dr. ", "").replace("Dra. ", "").split(" ").map((n) => n[0]).slice(0, 2).join("")}
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-semibold text-foreground-900">{sp.name}</p>
                        <p className="text-xs text-foreground-500">{sp.specialty} · {sp.subspecialty}</p>
                        <p className="mt-1 flex items-center gap-3 text-xs text-foreground-400">
                          <span className="flex items-center gap-1"><i className="ri-star-fill text-amber-500" /> {sp.rating}</span>
                          <span className="flex items-center gap-1"><i className="ri-time-line" /> {sp.avgResponseTime}</span>
                        </p>
                      </div>
                      <span className="shrink-0 text-sm font-bold text-foreground-900">{formatCurrency(sp.value)}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* Passo 4 */}
          {step === 3 && (
            <div>
              <h3 className="text-sm font-semibold text-foreground-950">Confirmação e pagamento</h3>
              <p className="mt-1 text-xs text-foreground-500">Revise o resumo antes de confirmar o envio.</p>
              <div className="mt-4 space-y-3 rounded-lg border border-background-200 bg-background-50 p-4">
                <div className="flex justify-between text-sm">
                  <span className="text-foreground-500">Especialista</span>
                  <span className="font-medium text-foreground-900">{chosenSpecialist.name}</span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-foreground-500">Itens compartilhados</span>
                  <span className="font-medium text-foreground-900">{selectedItems.length} item(ns)</span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-foreground-500">Prazo de consentimento</span>
                  <span className="font-medium text-foreground-900">{expiry}</span>
                </div>
                <div className="flex justify-between border-t border-background-200 pt-3 text-sm">
                  <span className="text-foreground-500">Valor da consulta</span>
                  <span className="text-base font-bold text-primary-700">{formatCurrency(chosenSpecialist.value)}</span>
                </div>
              </div>

              <div className="mt-4">
                <label className="mb-2 block text-xs font-semibold text-foreground-600">Quem paga?</label>
                <div className="flex items-center gap-2">
                  {([["clinica", "Clínica solicitante"], ["paciente", "Paciente"]] as const).map(([key, label]) => (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setPayer(key)}
                      className={`whitespace-nowrap rounded-full px-4 py-1.5 text-sm font-medium ${
                        payer === key ? "bg-primary-500 text-background-50" : "text-foreground-600 hover:bg-background-100"
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Navegação */}
          <div className="mt-6 flex items-center justify-between border-t border-background-200 pt-5">
            <button
              type="button"
              onClick={() => (step === 0 ? navigate("/second-opinion") : setStep(step - 1))}
              className="whitespace-nowrap rounded-md border border-background-200 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
            >
              {step === 0 ? "Cancelar" : "Voltar"}
            </button>
            {step < 3 ? (
              <button
                type="button"
                onClick={() => setStep(step + 1)}
                disabled={!canNext()}
                className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600 disabled:cursor-not-allowed disabled:opacity-50"
              >
                Continuar <i className="ri-arrow-right-line ml-1" />
              </button>
            ) : (
              <button
                type="button"
                onClick={confirm}
                className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
              >
                <i className="ri-check-line mr-1.5" /> Confirmar e enviar
              </button>
            )}
          </div>
        </Card>
      )}
    </div>
  );
}