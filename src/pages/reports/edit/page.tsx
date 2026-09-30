import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import PageHeader from "@/components/feature/PageHeader";
import Card, { CardHeader } from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { supabase } from "@/lib/supabase";
import { useAuth } from "@/hooks/useAuth";
import { getReport, updateReport, signReport } from "@/services/reports.service";
import { toUserMessage } from "@/lib/errors";
import { reportStatusMeta, examStatusMeta } from "@/lib/clinicalStatus";
import { formatDateTimePtBr } from "@/lib/clinicalIds";
import type { Exam, Report, ReportStatus } from "@/types/clinical";
import SignatureModal from "./components/SignatureModal";

interface TemplateRow {
  id: string;
  diagnosis: string | null;
  findings: string | null;
  impression: string | null;
  conduct: string | null;
}

const statusSteps: ReportStatus[] = ["draft", "review", "signed"];

function TextField({
  label,
  value,
  onChange,
  placeholder,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
}) {
  return (
    <div>
      <label className="mb-1 block text-sm font-semibold text-foreground-700">{label}</label>
      <textarea
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        rows={5}
        className="w-full resize-none rounded-md border border-background-200 bg-background-50 p-3 text-sm leading-relaxed text-foreground-900 focus:border-primary-400 focus:outline-none"
      />
      <p className="mt-1 text-right text-[11px] text-foreground-400">{value.length} caracteres</p>
    </div>
  );
}

export default function ReportEditor() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user, profile } = useAuth();

  const [report, setReport] = useState<Report | null>(null);
  const [exam, setExam] = useState<Exam | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);

  const [findings, setFindings] = useState("");
  const [impression, setImpression] = useState("");
  const [conduct, setConduct] = useState("");

  const [saveState, setSaveState] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const [templates, setTemplates] = useState<TemplateRow[]>([]);
  const [selectedTemplate, setSelectedTemplate] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const lastSaved = useRef({ findings: "", impression: "", conduct: "" });

  // Carrega o laudo real.
  useEffect(() => {
    let mounted = true;
    setLoading(true);
    setNotFound(false);
    if (!id) return;
    getReport(id)
      .then((r) => {
        if (!mounted) return;
        if (!r) {
          setNotFound(true);
          return;
        }
        setReport(r);
        const f = r.findings ?? "";
        const i = r.impression ?? "";
        const c = r.conduct ?? "";
        setFindings(f);
        setImpression(i);
        setConduct(c);
        lastSaved.current = { findings: f, impression: i, conduct: c };
        if (r.exam_id) {
          supabase
            .from("exams")
            .select("*")
            .eq("id", r.exam_id)
            .maybeSingle()
            .then(({ data }) => {
              if (mounted) setExam((data as Exam) ?? null);
            });
        }
      })
      .catch(() => {
        if (mounted) setNotFound(true);
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [id]);

  // Carrega modelos de laudo reais.
  useEffect(() => {
    supabase
      .from("report_templates")
      .select("id, diagnosis, findings, impression, conduct")
      .then(({ data }) => setTemplates((data as TemplateRow[]) ?? []));
  }, []);

  // Autosave com debounce.
  useEffect(() => {
    if (!report || report.status === "signed") return;
    if (
      lastSaved.current.findings === findings &&
      lastSaved.current.impression === impression &&
      lastSaved.current.conduct === conduct
    ) {
      return;
    }
    const t = setTimeout(async () => {
      setSaveState("saving");
      try {
        await updateReport(report.id, { findings, impression, conduct });
        lastSaved.current = { findings, impression, conduct };
        setSaveState("saved");
      } catch {
        setSaveState("error");
      }
    }, 1200);
    return () => clearTimeout(t);
  }, [findings, impression, conduct, report]);

  function flash(msg: string) {
    setToast(msg);
    setTimeout(() => setToast(null), 3000);
  }

  function applyTemplate(diag: string) {
    setSelectedTemplate(diag);
    const t = templates.find((x) => x.diagnosis === diag);
    if (t) {
      setFindings(t.findings ?? "");
      setImpression(t.impression ?? "");
      setConduct(t.conduct ?? "");
    }
  }

  async function saveNow() {
    if (!report) return;
    setSaveState("saving");
    try {
      await updateReport(report.id, { findings, impression, conduct });
      lastSaved.current = { findings, impression, conduct };
      setSaveState("saved");
      flash("Laudo salvo com sucesso.");
    } catch (err) {
      setSaveState("error");
      flash(toUserMessage(err, "Não foi possível salvar o laudo."));
    }
  }

  async function sendForReview() {
    if (!report) return;
    try {
      await updateReport(report.id, { findings, impression, conduct, status: "review" });
      setReport({ ...report, status: "review" });
      flash("Laudo enviado para revisão.");
    } catch (err) {
      flash(toUserMessage(err, "Não foi possível enviar para revisão."));
    }
  }

  function handleSign() {
    setModalOpen(true);
  }

  async function confirmSignature() {
    if (!report) return;
    setModalOpen(false);
    try {
      await signReport(report.id, user?.id ?? null, profile?.full_name ?? null);
      setReport({ ...report, status: "signed", signed_at: new Date().toISOString() });
      flash("Laudo assinado. Exame relacionado marcado como assinado.");
    } catch (err) {
      flash(toUserMessage(err, "Não foi possível assinar o laudo."));
    }
  }

  if (loading) {
    return (
      <div className="mx-auto max-w-[1400px]">
        <PageHeader crumbs={[{ label: "Clínico", to: "/reports" }, { label: "Carregando…" }]} title="Carregando laudo…" />
        <div className="h-64 animate-pulse rounded-lg bg-background-100" />
      </div>
    );
  }

  if (notFound || !report) {
    return (
      <div className="mx-auto max-w-[1400px]">
        <PageHeader crumbs={[{ label: "Clínico", to: "/reports" }, { label: "Laudo não encontrado" }]} title="Laudo não encontrado" />
        <Card className="flex flex-col items-center justify-center px-5 py-16 text-center">
          <i className="ri-file-warning-line mb-3 text-3xl text-foreground-300" />
          <p className="text-sm text-foreground-600">O laudo solicitado não existe ou foi removido.</p>
          <Link to="/reports" className="mt-4 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600">
            Voltar para laudos
          </Link>
        </Card>
      </div>
    );
  }

  const meta = reportStatusMeta(report.status);
  const currentStep = statusSteps.indexOf(report.status);
  const canSign = report.status !== "signed";

  return (
    <div className="mx-auto max-w-[1400px]">
      <PageHeader
        crumbs={[{ label: "Clínico", to: "/reports" }, { label: "Laudos", to: "/reports" }, { label: report.id }]}
        title={`Editar Laudo — ${report.type || "Laudo"}`}
        subtitle={`${report.patient ?? "Paciente"} · ${report.exam ?? "Exame"}${exam?.date ? ` · ${exam.date}` : ""}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => navigate("/reports")}
              className="whitespace-nowrap rounded-md border border-background-200 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
            >
              <i className="ri-arrow-left-line mr-1.5" /> Voltar
            </button>
            <button
              type="button"
              onClick={() => void saveNow()}
              disabled={report.status === "signed"}
              className="whitespace-nowrap rounded-md border border-background-200 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100 disabled:opacity-50"
            >
              <i className="ri-save-line mr-1.5" /> Salvar
            </button>
            <button
              type="button"
              onClick={() => void sendForReview()}
              disabled={report.status !== "draft"}
              className="whitespace-nowrap rounded-md border border-background-200 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100 disabled:opacity-50"
            >
              <i className="ri-send-plane-line mr-1.5" /> Enviar para Revisão
            </button>
            <button
              type="button"
              onClick={handleSign}
              disabled={!canSign}
              className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600 disabled:opacity-50"
            >
              <i className="ri-pen-nib-line mr-1.5" /> Assinar
            </button>
          </div>
        }
      />

      {toast && (
        <div className="mb-4 flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <i className="ri-checkbox-circle-line text-lg" />
          {toast}
          <button type="button" onClick={() => setToast(null)} className="ml-auto text-emerald-600 hover:text-emerald-800">
            <i className="ri-close-line" />
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          <Card>
            <CardHeader title="Dados do Exame" subtitle="Informações clínicas e do estudo" />
            <div className="grid grid-cols-2 gap-x-4 gap-y-4 p-5 sm:grid-cols-3">
              {[
                { label: "Paciente", value: report.patient ?? "—" },
                { label: "Exame de origem", value: report.exam ?? "—" },
                { label: "Modalidade", value: exam?.modality ?? "—" },
                { label: "Olho", value: exam?.eye ?? "—" },
                { label: "Data do exame", value: exam?.date ?? "—" },
                { label: "Médico responsável", value: report.physician ?? profile?.full_name ?? "—" },
              ].map((f) => (
                <div key={f.label}>
                  <p className="text-xs text-foreground-500">{f.label}</p>
                  <p className="mt-0.5 text-sm font-medium text-foreground-900">{f.value}</p>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <CardHeader title="Modelo de Laudo" subtitle="Selecione um modelo para pré-preencher os campos" />
            <div className="p-5">
              <select
                value={selectedTemplate}
                onChange={(e) => applyTemplate(e.target.value)}
                className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
              >
                <option value="">— Selecionar modelo por diagnóstico —</option>
                {templates.map((t) => (
                  <option key={t.id} value={t.diagnosis ?? ""}>
                    {t.diagnosis}
                  </option>
                ))}
              </select>
              <p className="mt-2 text-[11px] text-foreground-400">
                O modelo é apenas um ponto de partida. Edite livremente antes de assinar.
              </p>
            </div>
          </Card>

          <Card>
            <CardHeader
              title="Conteúdo do Laudo"
              subtitle="Descreva os achados e a conclusão clínica"
              action={
                <span className="flex items-center gap-1.5 whitespace-nowrap text-xs text-foreground-400">
                  {saveState === "saving" && (<><i className="ri-loader-4-line animate-spin" /> Salvando…</>)}
                  {saveState === "saved" && (<><i className="ri-check-line text-emerald-600" /> Salvo</>)}
                  {saveState === "error" && (<><i className="ri-error-warning-line text-rose-600" /> Erro ao salvar</>)}
                </span>
              }
            />
            <div className="space-y-5 p-5">
              <TextField label="Achados Clínicos" value={findings} onChange={setFindings} placeholder="Descreva os achados do exame..." />
              <TextField label="Impressão / Conclusão" value={impression} onChange={setImpression} placeholder="Conclusão diagnóstica..." />
              <TextField label="Conduta" value={conduct} onChange={setConduct} placeholder="Recomendações e seguimento..." />
            </div>
          </Card>
        </div>

        <div className="space-y-5">
          <Card>
            <CardHeader title="Status do Laudo" />
            <div className="p-5">
              <div className="mb-4 flex items-center justify-between">
                <Badge tone={meta.tone} dot>{meta.label}</Badge>
                <span className="text-xs text-foreground-400">
                  {report.updated_at ? formatDateTimePtBr(report.updated_at) : "—"}
                </span>
              </div>
              <ol className="space-y-2">
                {statusSteps.map((step, i) => {
                  const done = i <= currentStep;
                  const isCurrent = i === currentStep;
                  const sMeta = reportStatusMeta(step);
                  return (
                    <li key={step} className="flex items-center gap-2.5">
                      <span
                        className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px] ${
                          done ? "bg-primary-500 text-background-50" : "bg-background-200 text-foreground-400"
                        }`}
                      >
                        {done ? <i className="ri-check-line" /> : i + 1}
                      </span>
                      <span className={`text-sm ${isCurrent ? "font-semibold text-foreground-950" : done ? "text-foreground-600" : "text-foreground-400"}`}>
                        {sMeta.label}
                      </span>
                    </li>
                  );
                })}
              </ol>
              {report.status === "signed" && (
                <p className="mt-4 rounded-md bg-emerald-50 p-3 text-xs text-emerald-700">
                  <i className="ri-check-double-line mr-1" /> Exame relacionado marcado como <strong>Assinado</strong>.
                  {report.signed_at && ` Assinado em ${formatDateTimePtBr(report.signed_at)}.`}
                </p>
              )}
            </div>
          </Card>

          <Card>
            <CardHeader title="Assinatura" subtitle="Finalize o laudo" />
            <div className="space-y-4 p-5">
              {report.status === "signed" ? (
                <div className="rounded-md border border-emerald-200 bg-emerald-50 p-4">
                  <div className="flex items-center gap-2 text-emerald-800">
                    <i className="ri-shield-check-line text-xl" />
                    <span className="text-sm font-semibold">Laudo assinado</span>
                  </div>
                  <div className="mt-3 space-y-1 text-xs text-emerald-700">
                    <p>Médico: {report.physician ?? profile?.full_name ?? "—"}</p>
                    <p>Assinado em {report.signed_at ? formatDateTimePtBr(report.signed_at) : "—"}</p>
                  </div>
                </div>
              ) : (
                <p className="text-sm text-foreground-600">
                  Ao assinar, o laudo é finalizado (status <strong>Assinado</strong>), o exame é atualizado e
                  eventos são registrados na timeline do paciente.
                </p>
              )}
              {exam && (
                <div className="flex items-center justify-between rounded-md border border-background-200 bg-background-50 px-3 py-2">
                  <span className="text-xs text-foreground-500">Status do exame</span>
                  <Badge tone={examStatusMeta(exam.status).tone} dot>
                    {examStatusMeta(exam.status).label}
                  </Badge>
                </div>
              )}
            </div>
          </Card>
        </div>
      </div>

      {modalOpen && (
        <SignatureModal
          patient={report.patient ?? "Paciente"}
          reportId={report.id}
          physician={report.physician ?? profile?.full_name ?? "Médico"}
          crm={profile?.crm ?? "—"}
          onCancel={() => setModalOpen(false)}
          onConfirm={() => void confirmSignature()}
        />
      )}
    </div>
  );
}