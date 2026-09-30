import { useMemo, useState } from "react";
import PageHeader from "@/components/feature/PageHeader";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import {
  reportTemplates,
  examOptions,
  diagnosisOptions,
  type ReportTemplate,
} from "@/mocks/reportTemplates";

interface TemplateForm {
  exam: string;
  diagnosis: string;
  findings: string;
  impression: string;
  conduct: string;
  active: boolean;
}

const emptyForm: TemplateForm = {
  exam: examOptions[0],
  diagnosis: "",
  findings: "",
  impression: "",
  conduct: "",
  active: true,
};

export default function ReportTemplates() {
  const [examFilter, setExamFilter] = useState("Todos");
  const [diagnosisFilter, setDiagnosisFilter] = useState("Todos");
  const [query, setQuery] = useState("");

  const [editing, setEditing] = useState<ReportTemplate | null>(null);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState<TemplateForm>(emptyForm);
  const [saved, setSaved] = useState(false);

  const filtered = useMemo(
    () =>
      reportTemplates.filter(
        (t) =>
          (examFilter === "Todos" || t.exam === examFilter) &&
          (diagnosisFilter === "Todos" || t.diagnosis === diagnosisFilter) &&
          (!query ||
            t.diagnosis.toLowerCase().includes(query.toLowerCase()) ||
            t.findings.toLowerCase().includes(query.toLowerCase()))
      ),
    [examFilter, diagnosisFilter, query]
  );

  function openEdit(t: ReportTemplate) {
    setEditing(t);
    setCreating(false);
    setSaved(false);
    setForm({
      exam: t.exam,
      diagnosis: t.diagnosis,
      findings: t.findings,
      impression: t.impression,
      conduct: t.conduct,
      active: t.active,
    });
  }

  function openCreate() {
    setEditing(null);
    setCreating(true);
    setSaved(false);
    setForm(emptyForm);
  }

  function closePanel() {
    setEditing(null);
    setCreating(false);
  }

  function handleSave() {
    setSaved(true);
    setTimeout(() => {
      closePanel();
      setSaved(false);
    }, 1200);
  }

  const panelOpen = editing !== null || creating;

  return (
    <div className="mx-auto max-w-[1400px]">
      <PageHeader
        crumbs={[{ label: "Administração" }, { label: "Modelos de Laudo" }]}
        title="Modelos de Laudo"
        subtitle="Biblioteca central de modelos reutilizáveis por diagnóstico"
        actions={
          <button
            type="button"
            onClick={openCreate}
            className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
          >
            <i className="ri-add-line mr-1.5" /> Novo Modelo
          </button>
        }
      />

      {/* Filtros */}
      <div className="mb-4 flex flex-col gap-3 rounded-lg border border-background-200 bg-background-50 p-3 sm:flex-row sm:items-center">
        <div className="relative flex-1 max-w-xs">
          <i className="ri-search-line absolute left-3 top-1/2 -translate-y-1/2 text-sm text-foreground-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Buscar por diagnóstico ou conteúdo…"
            className="w-full rounded-md border border-background-200 bg-background-50 py-2 pl-9 pr-3 text-sm text-foreground-900 placeholder:text-foreground-400 focus:border-primary-400 focus:outline-none"
          />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={examFilter}
            onChange={(e) => setExamFilter(e.target.value)}
            className="rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-700 focus:outline-none"
          >
            {["Todos", ...examOptions].map((e) => (
              <option key={e}>{e}</option>
            ))}
          </select>
          <select
            value={diagnosisFilter}
            onChange={(e) => setDiagnosisFilter(e.target.value)}
            className="rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-700 focus:outline-none"
          >
            {["Todos", ...diagnosisOptions].map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </div>
      </div>

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[900px] text-sm">
            <thead>
              <tr className="border-b border-background-200 text-left text-xs font-semibold uppercase tracking-wider text-foreground-400">
                <th className="px-5 py-3">Exame</th>
                <th className="px-5 py-3">Diagnóstico / Modelo</th>
                <th className="px-5 py-3">Achados</th>
                <th className="px-5 py-3">Parecer</th>
                <th className="px-5 py-3">Ativo</th>
                <th className="px-5 py-3">Última atualização</th>
                <th className="px-5 py-3 text-right">Ações</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-background-100">
              {filtered.map((t) => (
                <tr key={t.id} className="transition-colors hover:bg-background-50">
                  <td className="px-5 py-3.5">
                    <Badge tone="secondary">{t.exam}</Badge>
                  </td>
                  <td className="px-5 py-3.5 font-medium text-foreground-900">{t.diagnosis}</td>
                  <td className="px-5 py-3.5">
                    {t.findings ? (
                      <span className="flex items-center gap-1 text-emerald-600">
                        <i className="ri-checkbox-circle-fill text-sm" /> Preenchido
                      </span>
                    ) : (
                      <span className="flex items-center gap-1 text-foreground-400">
                        <i className="ri-indeterminate-circle-line text-sm" /> Vazio
                      </span>
                    )}
                  </td>
                  <td className="px-5 py-3.5">
                    {t.impression ? (
                      <span className="flex items-center gap-1 text-emerald-600">
                        <i className="ri-checkbox-circle-fill text-sm" /> Preenchido
                      </span>
                    ) : (
                      <span className="flex items-center gap-1 text-foreground-400">
                        <i className="ri-indeterminate-circle-line text-sm" /> Vazio
                      </span>
                    )}
                  </td>
                  <td className="px-5 py-3.5">
                    <Badge tone={t.active ? "success" : "neutral"} dot>
                      {t.active ? "Ativo" : "Inativo"}
                    </Badge>
                  </td>
                  <td className="px-5 py-3.5 text-foreground-600">{t.updatedAt}</td>
                  <td className="px-5 py-3.5">
                    <div className="flex items-center justify-end gap-1">
                      <button
                        type="button"
                        onClick={() => openEdit(t)}
                        className="flex h-8 w-8 items-center justify-center rounded-md text-foreground-500 hover:bg-background-100 hover:text-primary-600"
                        aria-label="Editar modelo"
                      >
                        <i className="ri-edit-line text-lg" />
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
            <p className="text-sm text-foreground-500">Nenhum modelo corresponde aos filtros.</p>
          </div>
        )}
      </Card>

      {/* Painel lateral editar/criar */}
      {panelOpen && (
        <div className="fixed inset-0 z-50">
          <div className="absolute inset-0 bg-foreground-950/40" onClick={closePanel} />
          <div className="absolute right-0 top-0 flex h-full w-full max-w-lg flex-col bg-background-50 shadow-lg">
            <div className="flex items-center justify-between border-b border-background-200 px-5 py-4">
              <div>
                <h3 className="text-base font-bold text-foreground-950">
                  {editing ? "Editar Modelo" : "Novo Modelo"}
                </h3>
                <p className="mt-0.5 text-xs text-foreground-500">
                  {editing ? `Modelo ${editing.id}` : "Preencha os campos do modelo"}
                </p>
              </div>
              <button
                type="button"
                onClick={closePanel}
                className="flex h-8 w-8 items-center justify-center rounded-md text-foreground-500 hover:bg-background-100"
                aria-label="Fechar"
              >
                <i className="ri-close-line text-lg" />
              </button>
            </div>

            <div className="flex-1 space-y-4 overflow-y-auto p-5">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-foreground-600">Exame</label>
                  <select
                    value={form.exam}
                    onChange={(e) => setForm({ ...form, exam: e.target.value })}
                    className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
                  >
                    {examOptions.map((e) => (
                      <option key={e}>{e}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-foreground-600">Diagnóstico / Modelo</label>
                  <input
                    type="text"
                    value={form.diagnosis}
                    onChange={(e) => setForm({ ...form, diagnosis: e.target.value })}
                    list="diagnosis-list"
                    placeholder="Selecione ou digite…"
                    className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
                  />
                  <datalist id="diagnosis-list">
                    {diagnosisOptions.map((d) => (
                      <option key={d} value={d} />
                    ))}
                  </datalist>
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-foreground-600">Achados</label>
                <textarea
                  value={form.findings}
                  onChange={(e) => setForm({ ...form, findings: e.target.value })}
                  rows={7}
                  placeholder="Texto clínico padrão dos achados…"
                  className="w-full resize-none rounded-md border border-background-200 bg-background-50 p-3 text-sm leading-relaxed text-foreground-900 focus:border-primary-400 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-foreground-600">Parecer</label>
                <textarea
                  value={form.impression}
                  onChange={(e) => setForm({ ...form, impression: e.target.value })}
                  rows={4}
                  placeholder="Conclusão / parecer padrão…"
                  className="w-full resize-none rounded-md border border-background-200 bg-background-50 p-3 text-sm leading-relaxed text-foreground-900 focus:border-primary-400 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-foreground-600">Conduta (opcional)</label>
                <textarea
                  value={form.conduct}
                  onChange={(e) => setForm({ ...form, conduct: e.target.value })}
                  rows={3}
                  placeholder="Recomendações e seguimento…"
                  className="w-full resize-none rounded-md border border-background-200 bg-background-50 p-3 text-sm leading-relaxed text-foreground-900 focus:border-primary-400 focus:outline-none"
                />
              </div>

              <label className="flex items-center gap-2 text-sm text-foreground-700">
                <input
                  type="checkbox"
                  checked={form.active}
                  onChange={(e) => setForm({ ...form, active: e.target.checked })}
                  className="h-4 w-4 rounded border-background-300 text-primary-500 focus:ring-primary-400"
                />
                Modelo ativo (disponível para uso no Editor de Laudo)
              </label>
            </div>

            <div className="flex items-center justify-end gap-2 border-t border-background-200 px-5 py-4">
              {saved && (
                <span className="mr-auto flex items-center gap-1.5 text-sm text-emerald-600">
                  <i className="ri-checkbox-circle-line" /> Salvo com sucesso
                </span>
              )}
              <button
                type="button"
                onClick={closePanel}
                className="whitespace-nowrap rounded-md border border-background-200 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
              >
                Cancelar
              </button>
              <button
                type="button"
                onClick={handleSave}
                className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
              >
                <i className="ri-save-line mr-1.5" /> Salvar Modelo
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}