import { useState } from "react";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { portalRequests } from "@/mocks/patientPortal";

export default function PortalRequests() {
  const [showForm, setShowForm] = useState(false);
  const [type, setType] = useState("Segunda opinião");
  const [description, setDescription] = useState("");
  const [submitted, setSubmitted] = useState(false);

  function submit() {
    if (!description.trim()) return;
    setSubmitted(true);
    setDescription("");
    setShowForm(false);
    setTimeout(() => setSubmitted(false), 3000);
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-heading text-2xl font-bold text-foreground-950">Solicitações</h1>
          <p className="mt-1 text-sm text-foreground-500">
            Solicite uma segunda opinião ou uma cópia dos seus exames.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((v) => !v)}
          className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
        >
          <i className="ri-add-line mr-1.5" /> Nova solicitação
        </button>
      </div>

      {submitted && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <i className="ri-checkbox-circle-line text-lg" /> Solicitação enviada com sucesso.
        </div>
      )}

      {showForm && (
        <Card>
          <div className="space-y-4 p-5">
            <div>
              <label className="mb-1 block text-sm font-semibold text-foreground-700">Tipo de solicitação</label>
              <select
                value={type}
                onChange={(e) => setType(e.target.value)}
                className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2.5 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
              >
                <option>Segunda opinião</option>
                <option>Cópia de exame</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-sm font-semibold text-foreground-700">Descreva sua solicitação</label>
              <textarea
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                rows={4}
                maxLength={500}
                placeholder="Explique o que você precisa…"
                className="w-full resize-none rounded-md border border-background-200 bg-background-50 p-3 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
              />
              <p className="mt-1 text-right text-[11px] text-foreground-400">{description.length}/500 caracteres</p>
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowForm(false)}
                className="whitespace-nowrap rounded-md border border-background-200 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
              >
                Cancelar
              </button>
              <button
                type="button"
                onClick={submit}
                className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
              >
                Enviar solicitação
              </button>
            </div>
          </div>
        </Card>
      )}

      <div className="space-y-4">
        {portalRequests.map((r) => (
          <Card key={r.id}>
            <div className="flex items-start gap-4 p-5">
              <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-background-100 text-foreground-500">
                <i className="ri-question-answer-line text-xl" />
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-sm font-semibold text-foreground-900">{r.type}</p>
                  <Badge tone={r.status === "Concluída" ? "success" : r.status === "Recusada" ? "danger" : "warning"}>
                    {r.status}
                  </Badge>
                </div>
                <p className="mt-0.5 text-xs text-foreground-500">{r.date}</p>
                <p className="mt-2 text-sm text-foreground-700">{r.description}</p>
              </div>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}