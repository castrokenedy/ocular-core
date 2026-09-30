import { useState, type FormEvent } from "react";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import Modal from "./Modal";
import { useProcessingJobs } from "@/hooks/useConnectors";
import { createJob, updateJobStatus, retryJob } from "@/services/processingJobs.service";
import { jobStatusMeta, jobTypeLabel, PROCESSING_JOB_TYPES } from "@/lib/connectorStatus";
import { formatDateTimePtBr } from "@/lib/clinicalIds";
import { toUserMessage } from "@/lib/errors";
import type { ProcessingJob, ProcessingJobStatus } from "@/types/connector";

const inputClass =
  "w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 placeholder:text-foreground-400 focus:border-primary-400 focus:outline-none";

export default function JobsPanel() {
  const state = useProcessingJobs();
  const [open, setOpen] = useState(false);
  const [type, setType] = useState<string>(PROCESSING_JOB_TYPES[0]);
  const [entityType, setEntityType] = useState("imaging_study");
  const [entityId, setEntityId] = useState("");
  const [priority, setPriority] = useState("0");
  const [busy, setBusy] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const jobs = state.data ?? [];

  async function create(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      await createJob({
        type,
        entityType: entityType.trim() || null,
        entityId: entityId.trim() || null,
        priority: priority ? Number(priority) : 0,
      });
      setOpen(false);
      setEntityId("");
      state.reload();
    } catch (err) {
      setMessage(toUserMessage(err, "Não foi possível enfileirar o job."));
    } finally {
      setBusy(false);
    }
  }

  async function change(job: ProcessingJob, status: ProcessingJobStatus) {
    setBusyId(job.id);
    setMessage(null);
    try {
      await updateJobStatus(job.id, status, {
        error: status === "failed" ? "Falha simulada de processamento." : null,
      });
      state.reload();
    } catch (err) {
      setMessage(toUserMessage(err, "Não foi possível atualizar o job."));
    } finally {
      setBusyId(null);
    }
  }

  async function retry(job: ProcessingJob) {
    setBusyId(job.id);
    setMessage(null);
    try {
      await retryJob(job);
      state.reload();
    } catch (err) {
      setMessage(toUserMessage(err, "Não foi possível reprocessar o job."));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-foreground-500">
          Processamento assíncrono e resiliente — cada job tem tentativas, prioridade e erro.
        </p>
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
        >
          <i className="ri-add-line mr-1.5" /> Novo job
        </button>
      </div>

      {message && <div className="rounded-md bg-rose-100 px-4 py-2.5 text-sm text-rose-700">{message}</div>}

      <Card>
        {state.loading ? (
          <div className="space-y-2 p-5">
            {Array.from({ length: 3 }).map((_, i) => (
              <div key={i} className="h-14 animate-pulse rounded-md bg-background-100" />
            ))}
          </div>
        ) : state.error ? (
          <div className="flex flex-col items-center px-5 py-14 text-center">
            <p className="text-sm text-foreground-600">{state.error}</p>
            <button
              type="button"
              onClick={state.reload}
              className="mt-3 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
            >
              Tentar novamente
            </button>
          </div>
        ) : jobs.length === 0 ? (
          <div className="flex flex-col items-center px-5 py-14 text-center">
            <i className="ri-stack-line mb-3 text-3xl text-foreground-300" />
            <p className="text-sm text-foreground-600">Nenhum job de processamento na fila.</p>
          </div>
        ) : (
          <ul className="divide-y divide-background-100">
            {jobs.map((job) => {
              const meta = jobStatusMeta(job.status);
              const running = busyId === job.id;
              const done = job.status === "succeeded" || job.status === "failed";
              return (
                <li key={job.id} className="flex flex-wrap items-center gap-3 px-5 py-4">
                  <span className="flex h-9 w-9 items-center justify-center rounded-md bg-background-100 text-foreground-500">
                    <i className={meta.icon} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-sm font-semibold text-foreground-900">
                        {jobTypeLabel(job.type)}
                      </p>
                      <Badge tone={meta.tone} dot>
                        {meta.label}
                      </Badge>
                      <span className="rounded bg-background-100 px-1.5 py-0.5 text-[10px] font-semibold text-foreground-500">
                        prioridade {job.priority}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-foreground-500">
                      {job.entity_type ?? "—"}
                      {job.entity_id ? ` · ${job.entity_id}` : ""} · tentativas {job.attempts}/
                      {job.max_attempts}
                    </p>
                    <p className="mt-0.5 text-[11px] text-foreground-400">
                      criado {formatDateTimePtBr(job.created_at)}
                      {job.completed_at ? ` · concluído ${formatDateTimePtBr(job.completed_at)}` : ""}
                    </p>
                    {job.error && (
                      <p className="mt-1 text-[11px] text-rose-600">
                        <i className="ri-error-warning-line mr-1" />
                        {job.error}
                      </p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    {job.status === "queued" && (
                      <button
                        type="button"
                        onClick={() => change(job, "running")}
                        disabled={running}
                        className="whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-foreground-700 hover:bg-background-100 hover:text-primary-600 disabled:opacity-50"
                      >
                        <i className="ri-play-line mr-1" /> Iniciar
                      </button>
                    )}
                    {(job.status === "running" || job.status === "retrying") && (
                      <>
                        <button
                          type="button"
                          onClick={() => change(job, "succeeded")}
                          disabled={running}
                          className="whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-emerald-700 hover:bg-emerald-50 disabled:opacity-50"
                        >
                          <i className="ri-check-line mr-1" /> Concluir
                        </button>
                        <button
                          type="button"
                          onClick={() => change(job, "failed")}
                          disabled={running}
                          className="whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-rose-600 hover:bg-rose-50 disabled:opacity-50"
                        >
                          <i className="ri-close-line mr-1" /> Falhar
                        </button>
                      </>
                    )}
                    {done && (
                      <button
                        type="button"
                        onClick={() => retry(job)}
                        disabled={running}
                        className="whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-foreground-700 hover:bg-background-100 hover:text-primary-600 disabled:opacity-50"
                      >
                        <i className="ri-restart-line mr-1" /> Reprocessar
                      </button>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Card>

      <Modal
        open={open}
        onClose={() => setOpen(false)}
        title="Novo job de processamento"
        subtitle="Enfileira trabalho assíncrono para um worker"
      >
        <form onSubmit={create} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-foreground-600">Tipo</label>
            <select value={type} onChange={(e) => setType(e.target.value)} className={inputClass}>
              {PROCESSING_JOB_TYPES.map((t) => (
                <option key={t} value={t}>
                  {jobTypeLabel(t)}
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-foreground-600">
                Tipo da entidade
              </label>
              <input
                value={entityType}
                onChange={(e) => setEntityType(e.target.value)}
                placeholder="imaging_study"
                className={inputClass}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-foreground-600">
                ID da entidade
              </label>
              <input
                value={entityId}
                onChange={(e) => setEntityId(e.target.value)}
                placeholder="uuid"
                className={inputClass}
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-foreground-600">Prioridade</label>
            <input
              type="number"
              value={priority}
              onChange={(e) => setPriority(e.target.value)}
              className={inputClass}
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="whitespace-nowrap rounded-md border border-background-200 bg-background-50 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={busy}
              className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600 disabled:opacity-60"
            >
              {busy ? "Enfileirando…" : "Enfileirar job"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}