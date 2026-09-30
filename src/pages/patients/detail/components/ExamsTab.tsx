import { useState } from "react";
import { useNavigate } from "react-router-dom";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { examStatusMeta, reportStatusMeta } from "@/lib/clinicalStatus";
import { createReportForExam } from "@/services/reports.service";
import { toUserMessage } from "@/lib/errors";
import type { Exam, ExamImage, Report } from "@/types/clinical";

interface ExamsTabProps {
  patientId: string;
  patientName: string;
  physicianName: string;
  exams: Exam[];
  images: ExamImage[];
  reports: Report[];
  loading: boolean;
  error: string | null;
  onReload: () => void;
  onUploadImages: (examId: string) => void;
  onNewExam: () => void;
}

function groupBySession(exams: Exam[]) {
  const groups = new Map<string, Exam[]>();
  for (const e of exams) {
    const key = e.session_id || e.date || e.id;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key)!.push(e);
  }
  return Array.from(groups.entries()).map(([key, items]) => ({
    key,
    label: items[0].date || "Sessão",
    exams: items,
  }));
}

export default function ExamsTab({
  patientId,
  patientName,
  physicianName,
  exams,
  images,
  reports,
  loading,
  error,
  onReload,
  onUploadImages,
  onNewExam,
}: ExamsTabProps) {
  const navigate = useNavigate();
  const [busyExam, setBusyExam] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  if (loading) {
    return (
      <div className="space-y-4">
        {Array.from({ length: 2 }).map((_, i) => (
          <div key={i} className="h-28 animate-pulse rounded-lg bg-background-100" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <Card className="flex flex-col items-center justify-center px-5 py-16 text-center">
        <i className="ri-error-warning-line mb-3 text-3xl text-foreground-400" />
        <p className="text-sm text-foreground-600">{error}</p>
        <button
          type="button"
          onClick={onReload}
          className="mt-4 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
        >
          Tentar novamente
        </button>
      </Card>
    );
  }

  if (exams.length === 0) {
    return (
      <Card className="flex flex-col items-center justify-center px-5 py-16 text-center">
        <i className="ri-scan-2-line mb-3 text-3xl text-foreground-300" />
        <p className="text-sm text-foreground-600">Nenhum exame registrado.</p>
        <button
          type="button"
          onClick={onNewExam}
          className="mt-4 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
        >
          <i className="ri-add-line mr-1.5" /> Adicionar primeiro exame
        </button>
      </Card>
    );
  }

  async function openOrCreateReport(exam: Exam) {
    const existing = reports.find((r) => r.exam_id === exam.id);
    if (existing) {
      navigate(`/reports/${existing.id}`);
      return;
    }
    setBusyExam(exam.id);
    setMessage(null);
    try {
      const report = await createReportForExam(exam.id, patientId, physicianName);
      navigate(`/reports/${report.id}`);
    } catch (err) {
      setMessage(toUserMessage(err, "Não foi possível criar o laudo. Tente novamente."));
    } finally {
      setBusyExam(null);
    }
  }

  const sessions = groupBySession(exams);

  return (
    <div className="space-y-5">
      {message && (
        <div className="rounded-md bg-rose-100 px-4 py-2.5 text-sm text-rose-700">{message}</div>
      )}
      {sessions.map((session) => (
        <Card key={session.key}>
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-background-200 bg-background-50 px-5 py-3">
            <div className="flex items-center gap-2">
              <i className="ri-calendar-event-line text-foreground-400" />
              <h3 className="text-sm font-semibold text-foreground-950">{session.label}</h3>
              <span className="rounded-full bg-background-100 px-2 py-0.5 text-[11px] font-semibold text-foreground-500">
                {session.exams.length} exame{session.exams.length > 1 ? "s" : ""}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onNewExam}
                className="whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-foreground-600 hover:bg-background-100"
              >
                <i className="ri-add-line mr-1" /> Novo exame
              </button>
              <button
                type="button"
                onClick={() => {
                  const first = session.exams.find((e) => images.some((i) => i.exam_id === e.id));
                  navigate(
                    first
                      ? `/viewer?patientId=${patientId}&examId=${first.id}`
                      : `/viewer?patientId=${patientId}&examId=${session.exams[0].id}`
                  );
                }}
                className="whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-foreground-600 hover:bg-background-100 hover:text-primary-600"
              >
                <i className="ri-focus-3-line mr-1" /> Visualizador
              </button>
            </div>
          </div>

          <ul className="divide-y divide-background-100">
            {session.exams.map((exam) => {
              const thumb = images.find((i) => i.exam_id === exam.id)?.url;
              const imgCount = images.filter((i) => i.exam_id === exam.id).length;
              const report = reports.find((r) => r.exam_id === exam.id);
              const examMeta = examStatusMeta(exam.status);
              const repMeta = reportStatusMeta(report?.status ?? exam.report_status);
              return (
                <li key={exam.id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center">
                  <div className="flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-md border border-background-200 bg-background-100">
                    {thumb ? (
                      <img
                        src={thumb}
                        alt={`${exam.type} ${exam.eye ?? ""}`}
                        title={`${exam.type} — ${patientName}`}
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <i className="ri-image-line text-xl text-foreground-300" />
                    )}
                  </div>

                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-sm font-semibold text-foreground-900">{exam.type}</p>
                      {exam.eye && (
                        <span className="rounded bg-background-100 px-1.5 py-0.5 text-[10px] font-semibold text-foreground-500">
                          {exam.eye}
                        </span>
                      )}
                      {exam.modality && <Badge tone="secondary">{exam.modality}</Badge>}
                    </div>
                    <p className="mt-1 text-xs text-foreground-500">
                      {exam.date || "—"}
                      {exam.device ? ` · ${exam.device}` : ""}
                    </p>
                    <p className="mt-0.5 text-xs text-foreground-400">
                      <i className="ri-image-2-line mr-0.5" /> {imgCount} imagem{imgCount === 1 ? "" : "s"}
                      {exam.accession_number && <span className="ml-2">· Accession {exam.accession_number}</span>}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-3">
                    <div className="text-right">
                      <p className="text-[11px] text-foreground-400">Exame</p>
                      <Badge tone={examMeta.tone} dot>{examMeta.label}</Badge>
                    </div>
                    <div className="text-right">
                      <p className="text-[11px] text-foreground-400">Laudo</p>
                      <Badge tone={repMeta.tone}>{repMeta.label}</Badge>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => navigate(`/viewer?patientId=${patientId}&examId=${exam.id}`)}
                        className="whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-foreground-700 hover:bg-background-100 hover:text-primary-600"
                      >
                        <i className="ri-focus-3-line mr-1" /> Ver
                      </button>
                      <button
                        type="button"
                        onClick={() => void openOrCreateReport(exam)}
                        disabled={busyExam === exam.id}
                        className="whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-foreground-700 hover:bg-background-100 hover:text-primary-600 disabled:opacity-50"
                      >
                        <i className="ri-file-text-line mr-1" />
                        {busyExam === exam.id ? "…" : report ? "Abrir laudo" : "Criar laudo"}
                      </button>
                      <button
                        type="button"
                        onClick={() => onUploadImages(exam.id)}
                        className="whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-foreground-700 hover:bg-background-100 hover:text-primary-600"
                      >
                        <i className="ri-image-add-line mr-1" /> Imagens
                      </button>
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        </Card>
      ))}
    </div>
  );
}