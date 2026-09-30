import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { usePatientImaging } from "@/hooks/useImaging";
import { createStudyFromExam } from "@/services/imaging.service";
import { toUserMessage } from "@/lib/errors";
import { formatDatePtBr } from "@/lib/clinicalIds";
import { imagingSourceLabel, imagingStatusMeta } from "@/lib/imagingStatus";
import type { Exam } from "@/types/clinical";

interface StudiesTabProps {
  patientId: string;
  exams: Exam[];
  onReload: () => void;
}

export default function StudiesTab({ patientId, exams, onReload }: StudiesTabProps) {
  const state = usePatientImaging(patientId);
  const studies = state.data?.studies ?? [];
  const legacy = state.data?.legacy ?? [];

  const [selectedExamId, setSelectedExamId] = useState(exams[0]?.id ?? "");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const examName = useMemo(() => {
    const map = new Map(exams.map((e) => [e.id, e]));
    return (id: string | null) => (id ? map.get(id) : undefined);
  }, [exams]);

  async function createFromExam() {
    if (!selectedExamId) return;
    setBusy(true);
    setMessage(null);
    try {
      await createStudyFromExam(selectedExamId, patientId);
      setMessage("Estudo criado e organizado em séries.");
      state.reload();
      onReload();
    } catch (err) {
      setMessage(toUserMessage(err, "Não foi possível criar o estudo."));
    } finally {
      setBusy(false);
    }
  }

  if (state.loading) {
    return (
      <div className="space-y-4">
        {Array.from({ length: 2 }).map((_, i) => (
          <div key={i} className="h-32 animate-pulse rounded-lg bg-background-100" />
        ))}
      </div>
    );
  }

  if (state.error) {
    return (
      <Card className="flex flex-col items-center justify-center px-5 py-16 text-center">
        <i className="ri-error-warning-line mb-3 text-3xl text-foreground-400" />
        <p className="text-sm text-foreground-600">{state.error}</p>
        <button
          type="button"
          onClick={state.reload}
          className="mt-4 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
        >
          Tentar novamente
        </button>
      </Card>
    );
  }

  return (
    <div className="space-y-5">
      {/* Toolbar */}
      <Card>
        <div className="flex flex-col gap-3 p-5 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h3 className="text-sm font-semibold text-foreground-950">Estudos de imagem estruturados</h3>
            <p className="mt-1 text-xs text-foreground-500">
              Cada exame pode ser organizado em Study → Series → Instances (fundação para DICOM).
            </p>
          </div>
          <div className="flex flex-wrap items-end gap-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-foreground-600">Exame de origem</label>
              <select
                value={selectedExamId}
                onChange={(e) => setSelectedExamId(e.target.value)}
                disabled={exams.length === 0}
                className="rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none disabled:opacity-50"
              >
                {exams.length === 0 && <option value="">Nenhum exame</option>}
                {exams.map((e) => (
                  <option key={e.id} value={e.id}>
                    {e.type} — {e.eye ?? "—"} · {e.date ?? ""}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              disabled={busy || exams.length === 0}
              onClick={() => void createFromExam()}
              className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600 disabled:opacity-50"
            >
              <i className="ri-add-line mr-1.5" /> {busy ? "Criando…" : "Criar estudo"}
            </button>
          </div>
        </div>
        {message && (
          <div className="border-t border-background-200 px-5 py-2.5 text-xs text-foreground-600">{message}</div>
        )}
      </Card>

      {studies.length === 0 && legacy.length === 0 ? (
        <Card className="flex flex-col items-center justify-center px-5 py-16 text-center">
          <i className="ri-folder-2-line mb-3 text-3xl text-foreground-300" />
          <p className="text-sm text-foreground-600">Nenhum estudo de imagem registrado.</p>
          <p className="mt-1 text-xs text-foreground-400">
            Adicione imagens a um exame e organize-as em um estudo.
          </p>
        </Card>
      ) : (
        <>
          {studies.map((group) => {
            const meta = imagingStatusMeta(group.study.status);
            const exam = examName(group.study.exam_id);
            return (
              <Card key={group.study.id}>
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-background-200 bg-background-50 px-5 py-3">
                  <div className="flex items-center gap-2">
                    <i className="ri-scan-2-line text-foreground-400" />
                    <h3 className="text-sm font-semibold text-foreground-950">
                      {group.study.study_description ?? group.study.modality ?? "Estudo"}
                    </h3>
                    <Badge tone={meta.tone} dot>{meta.label}</Badge>
                    <Badge tone="secondary">{imagingSourceLabel(group.study.source)}</Badge>
                  </div>
                  <p className="text-xs text-foreground-500">
                    {group.study.study_date ? formatDatePtBr(group.study.study_date) : "—"}
                    {exam ? ` · ${exam.type}` : ""}
                  </p>
                </div>
                <ul className="divide-y divide-background-100">
                  {group.series.map((s) => {
                    const first = s.instances[0];
                    return (
                      <li key={s.series.id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center">
                        <div className="flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-md border border-background-200 bg-background-100">
                          {first?.thumbnailUrl ? (
                            <img src={first.thumbnailUrl} alt={s.series.series_description ?? "Série"} className="h-full w-full object-cover" />
                          ) : (
                            <i className="ri-stack-line text-xl text-foreground-300" />
                          )}
                        </div>
                        <div className="min-w-0 flex-1">
                          <p className="text-sm font-semibold text-foreground-900">
                            Serie {s.series.series_number ?? "—"}
                          </p>
                          <p className="mt-0.5 text-xs text-foreground-500">
                            {s.series.series_description ?? s.series.modality ?? "—"}
                            {s.series.laterality ? ` · ${s.series.laterality}` : ""}
                          </p>
                          <p className="mt-0.5 text-xs text-foreground-400">
                            {s.instances.length} instância{s.instances.length === 1 ? "" : "s"}
                          </p>
                        </div>
                        {first && (
                          <Link
                            to={`/viewer?patientId=${patientId}${group.study.exam_id ? `&examId=${group.study.exam_id}` : ""}&studyId=${group.study.id}&seriesId=${s.series.id}`}
                            className="whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-foreground-700 hover:bg-background-100 hover:text-primary-600"
                          >
                            <i className="ri-focus-3-line mr-1" /> Abrir no Viewer
                          </Link>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </Card>
            );
          })}

          {legacy.length > 0 && (
            <Card>
              <div className="border-b border-background-200 px-5 py-3">
                <h3 className="text-sm font-semibold text-foreground-950">Imagens não estruturadas</h3>
                <p className="mt-0.5 text-xs text-foreground-500">
                  Imagens enviadas diretamente ao exame (compatibilidade Sprint 01).
                </p>
              </div>
              <div className="grid grid-cols-2 gap-3 p-5 sm:grid-cols-4 lg:grid-cols-6">
                {legacy.slice(0, 12).map((img) => (
                  <Link
                    key={img.id}
                    to={`/viewer?patientId=${patientId}${img.examId ? `&examId=${img.examId}` : ""}&imageId=${img.id}`}
                    className="group overflow-hidden rounded-md border border-background-200 bg-background-50"
                  >
                    <div className="aspect-square w-full overflow-hidden bg-background-100">
                      {img.thumbnailUrl ? (
                        <img src={img.thumbnailUrl} alt={img.filename} className="h-full w-full object-cover" />
                      ) : (
                        <div className="flex h-full w-full items-center justify-center text-foreground-300">
                          <i className="ri-image-line" />
                        </div>
                      )}
                    </div>
                  </Link>
                ))}
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
}