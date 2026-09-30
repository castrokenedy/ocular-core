import { useMemo, useState } from "react";
import PageHeader from "@/components/feature/PageHeader";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { useAsyncData } from "@/hooks/useAsyncData";
import { usePatients } from "@/hooks/usePatients";
import { formatDateTimePtBr, formatDatePtBr, ageFromDob } from "@/lib/clinicalIds";
import { toUserMessage } from "@/lib/errors";
import { imagingSourceLabel, imagingStatusMeta } from "@/lib/imagingStatus";
import {
  archiveStudy,
  linkStudyToExam,
  listUnmatchedStudies,
  matchDeviceForStudy,
  matchStudyToPatient,
} from "@/services/imaging.service";
import { listPatientCandidates, matchOutcomeLabel, matchStudyToPatients } from "@/services/patientMatching.service";
import { createPatient } from "@/services/patients.service";
import { listExamsByPatient } from "@/services/exams.service";
import type { ImagingStudy, PatientMatchResult } from "@/types/imaging";
import type { Patient } from "@/types/clinical";

function sameDay(a: string | null | undefined, b: string | null | undefined): boolean {
  if (!a || !b) return false;
  const da = new Date(a);
  const db = new Date(b);
  if (Number.isNaN(da.getTime()) || Number.isNaN(db.getTime())) return false;
  return da.toDateString() === db.toDateString();
}

interface StudyWithMatch {
  study: ImagingStudy;
  match: PatientMatchResult;
  candidates: PatientMatchResult[];
  deviceLabel: string;
}

type LinkTab = "existing" | "new";
type ModalKind = "link" | "metadata" | "ignore" | null;

const ignoreReasons = ["Estudo duplicado", "Exame de teste", "Erro de equipamento", "Outro motivo"];

function deviceLabelFromStudy(study: ImagingStudy): string {
  const meta = (study.metadata ?? {}) as Record<string, unknown>;
  const man = typeof meta.manufacturer === "string" ? meta.manufacturer : null;
  const model = typeof meta.manufacturerModelName === "string" ? meta.manufacturerModelName : null;
  if (!man && !model) return "Equipamento não identificado";
  return [man, model].filter(Boolean).join(" ");
}

export default function UnmatchedStudies() {
  const state = useAsyncData<StudyWithMatch[]>(async () => {
    const studies = await listUnmatchedStudies();
    return Promise.all(
      studies.map(async (study) => {
        const [match, candidates, deviceId] = await Promise.all([
          matchStudyToPatients(study),
          listPatientCandidates(study, 5),
          matchDeviceForStudy(study),
        ]);
        return {
          study,
          match,
          candidates,
          deviceLabel: deviceId
            ? "Equipamento identificado"
            : deviceLabelFromStudy(study),
        };
      })
    );
  }, []);

  const items = state.data ?? [];
  const [active, setActive] = useState<StudyWithMatch | null>(null);
  const [modal, setModal] = useState<ModalKind>(null);
  const [linkTab, setLinkTab] = useState<LinkTab>("existing");
  const [search, setSearch] = useState("");
  const [createForm, setCreateForm] = useState({ name: "", dob: "", sex: "F" });
  const [ignoreReason, setIgnoreReason] = useState(ignoreReasons[0]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const patientsState = usePatients({ search, status: "Todas", page: 0, pageSize: 8 });
  const suggestions = patientsState.data?.items ?? [];

  const openModal = (kind: ModalKind, item: StudyWithMatch) => {
    setActive(item);
    setModal(kind);
    setLinkTab("existing");
    setSearch(item.study.patient_name_raw ?? "");
    setCreateForm({
      name: item.study.patient_name_raw ?? "",
      dob: item.study.patient_birth_date_raw ?? "",
      sex: item.study.patient_sex_raw ?? "F",
    });
    setIgnoreReason(ignoreReasons[0]);
    setError(null);
  };

  const closeModal = () => {
    setModal(null);
    setActive(null);
    setError(null);
  };

  const flash = (message: string) => {
    setToast(message);
    setTimeout(() => setToast(null), 3000);
  };

  const confirmLink = async (patient: Patient, confidence: number) => {
    if (!active) return;
    setBusy(true);
    setError(null);
    try {
      await matchStudyToPatient(active.study.id, patient.id, confidence);
      // Exam matching: procura um exame do paciente com modalidade compatível
      // (preferindo o mesmo dia do estudo). Só associa em caso de correspondência.
      const exams = await listExamsByPatient(patient.id);
      const compatible = exams.find(
        (e) =>
          (!active.study.modality || e.modality === active.study.modality) &&
          (!active.study.study_date || !e.performed_at || sameDay(e.performed_at, active.study.study_date))
      );
      if (compatible) {
        await linkStudyToExam(active.study.id, compatible.id);
      }
      closeModal();
      flash(
        compatible
          ? `Estudo vinculado a ${patient.name} e ao exame ${compatible.type}.`
          : `Estudo vinculado a ${patient.name}.`
      );
      state.reload();
    } catch (err) {
      setError(toUserMessage(err, "Não foi possível vincular o estudo."));
    } finally {
      setBusy(false);
    }
  };

  const handleCreateAndLink = async () => {
    if (!active) return;
    if (!createForm.name.trim()) {
      setError("Informe o nome do paciente.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const patient = await createPatient({
        name: createForm.name.trim(),
        dob: createForm.dob || null,
        sex: createForm.sex || null,
        status: "Novo",
      });
      await matchStudyToPatient(active.study.id, patient.id, 100);
      closeModal();
      flash(`Paciente ${patient.name} criado e estudo vinculado.`);
      state.reload();
    } catch (err) {
      setError(toUserMessage(err, "Não foi possível criar o paciente."));
    } finally {
      setBusy(false);
    }
  };

  const handleArchive = async () => {
    if (!active) return;
    setBusy(true);
    setError(null);
    try {
      await archiveStudy(active.study.id, ignoreReason);
      closeModal();
      flash("Estudo arquivado.");
      state.reload();
    } catch (err) {
      setError(toUserMessage(err, "Não foi possível arquivar o estudo."));
    } finally {
      setBusy(false);
    }
  };

  const confidenceBadge = useMemo(
    () => (item: StudyWithMatch) => {
      const { outcome, confidence } = item.match;
      if (outcome === "MATCHED") return <Badge tone="primary">{`Correspondência ${confidence}%`}</Badge>;
      if (outcome === "POSSIBLE_MATCH") return <Badge tone="warning">{`Possível ${confidence}%`}</Badge>;
      if (outcome === "CONFLICT") return <Badge tone="danger">Conflito — revisão manual</Badge>;
      return <Badge tone="secondary">Sem correspondência</Badge>;
    },
    []
  );

  return (
    <div className="mx-auto max-w-[1200px]">
      <PageHeader
        crumbs={[{ label: "Imagem" }, { label: "Equipamentos", to: "/devices" }, { label: "Estudos Sem Correspondência" }]}
        title="Estudos Sem Correspondência"
        subtitle="Estudos que exigem confirmação humana antes da vinculação"
        actions={
          <button
            type="button"
            onClick={state.reload}
            className="whitespace-nowrap rounded-md border border-background-200 bg-background-50 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
          >
            <i className="ri-refresh-line mr-1.5" /> Atualizar
          </button>
        }
      />

      {toast && (
        <div className="mb-4 flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <i className="ri-checkbox-circle-line text-lg" />
          {toast}
        </div>
      )}

      <Card>
        {state.loading ? (
          <div className="space-y-3 p-5">
            {Array.from({ length: 3 }).map((_, i) => (
              <div key={i} className="h-20 animate-pulse rounded-lg bg-background-100" />
            ))}
          </div>
        ) : state.error ? (
          <div className="flex flex-col items-center justify-center px-5 py-16 text-center">
            <i className="ri-error-warning-line mb-3 text-3xl text-foreground-400" />
            <p className="text-sm text-foreground-600">{state.error}</p>
            <button
              type="button"
              onClick={state.reload}
              className="mt-4 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
            >
              Tentar novamente
            </button>
          </div>
        ) : items.length === 0 ? (
          <div className="py-16 text-center">
            <i className="ri-checkbox-circle-line text-3xl text-emerald-500" />
            <p className="mt-2 text-sm text-foreground-500">
              Nenhum estudo sem correspondência pendente.
            </p>
          </div>
        ) : (
          <ul className="divide-y divide-background-100">
            {items.map((item) => {
              const s = item.study;
              const statusMeta = imagingStatusMeta(s.status);
              return (
                <li key={s.id} className="flex flex-col gap-4 p-5 lg:flex-row lg:items-center">
                  <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-lg bg-background-100 text-foreground-500">
                    <i className="ri-scan-2-line text-2xl" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-sm font-semibold text-foreground-900">
                        {s.patient_name_raw ?? "Paciente não identificado"}
                      </p>
                      <Badge tone={statusMeta.tone} dot>{statusMeta.label}</Badge>
                      {confidenceBadge(item)}
                    </div>
                    <p className="mt-1 text-xs text-foreground-500">
                      {s.modality ?? "—"} · {s.study_description ?? "Sem descrição"} ·{" "}
                      {s.study_date ? formatDatePtBr(s.study_date) : "—"}
                    </p>
                    <p className="mt-1 text-xs text-foreground-400">
                      Nasc. {s.patient_birth_date_raw ?? "—"} · ID recebido {s.patient_id_raw ?? "—"} · Nº de acesso{" "}
                      {s.accession_number ?? "—"}
                    </p>
                    <p className="mt-1 text-xs text-foreground-400">
                      Origem {imagingSourceLabel(s.source)} · {item.deviceLabel} · Recebido{" "}
                      {formatDateTimePtBr(s.received_at)}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => openModal("metadata", item)}
                      className="whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-foreground-700 hover:bg-background-100"
                    >
                      <i className="ri-file-list-3-line mr-1" /> Metadata
                    </button>
                    <button
                      type="button"
                      onClick={() => openModal("link", item)}
                      className="whitespace-nowrap rounded-md bg-primary-500 px-3 py-1.5 text-xs font-semibold text-background-50 hover:bg-primary-600"
                    >
                      <i className="ri-link-m mr-1" /> Associar paciente
                    </button>
                    <button
                      type="button"
                      onClick={() => openModal("ignore", item)}
                      className="whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-foreground-500 hover:bg-background-100 hover:text-rose-600"
                    >
                      <i className="ri-archive-line mr-1" /> Arquivar
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Card>

      {/* Modal: Metadata */}
      {modal === "metadata" && active && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-foreground-950/40" onClick={closeModal} />
          <div className="relative max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-xl bg-background-50 p-6">
            <div className="flex items-start justify-between">
              <h3 className="text-base font-bold text-foreground-950">Metadata do Estudo</h3>
              <button type="button" onClick={closeModal} className="flex h-8 w-8 items-center justify-center rounded-md text-foreground-500 hover:bg-background-100">
                <i className="ri-close-line text-lg" />
              </button>
            </div>
            <dl className="mt-4 space-y-2.5 text-sm">
              {[
                ["StudyInstanceUID", active.study.study_instance_uid ?? "—"],
                ["Nº de acesso", active.study.accession_number ?? "—"],
                ["Descrição", active.study.study_description ?? "—"],
                ["Modalidade", active.study.modality ?? "—"],
                ["Origem", imagingSourceLabel(active.study.source)],
                ["Paciente (recebido)", active.study.patient_name_raw ?? "—"],
                ["ID (recebido)", active.study.patient_id_raw ?? "—"],
                ["Nascimento (recebido)", active.study.patient_birth_date_raw ?? "—"],
                ["Equipamento", active.deviceLabel],
                ["Resultado do matching", matchOutcomeLabel(active.match.outcome)],
                ["Confiança", `${active.match.confidence}%`],
              ].map(([k, v]) => (
                <div key={k} className="flex justify-between gap-4">
                  <dt className="shrink-0 text-foreground-500">{k}</dt>
                  <dd className="truncate text-right font-medium text-foreground-900">{v}</dd>
                </div>
              ))}
            </dl>
            {active.match.reasons.length > 0 && (
              <div className="mt-4 rounded-md bg-background-100 p-3">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-foreground-400">
                  Sinais de correspondência
                </p>
                <ul className="mt-1.5 space-y-0.5">
                  {active.match.reasons.map((r) => (
                    <li key={r} className="text-xs text-foreground-600">• {r}</li>
                  ))}
                </ul>
              </div>
            )}
            {active.study.metadata && (
              <div className="mt-4">
                <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-foreground-400">
                  Tags adicionais
                </p>
                <pre className="max-h-40 overflow-auto rounded-md bg-foreground-950 p-3 text-[11px] leading-relaxed text-background-50">
                  {JSON.stringify(active.study.metadata, null, 2)}
                </pre>
              </div>
            )}
            <div className="mt-5 flex justify-end">
              <button type="button" onClick={closeModal} className="whitespace-nowrap rounded-md border border-background-200 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100">
                Fechar
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal: Associar / Criar */}
      {modal === "link" && active && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-foreground-950/40" onClick={closeModal} />
          <div className="relative max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-xl bg-background-50 p-6">
            <h3 className="text-base font-bold text-foreground-950">Associar Estudo</h3>
            <p className="mt-1 text-xs text-foreground-500">
              {active.study.patient_name_raw ?? "Paciente não identificado"} · {active.study.modality ?? "—"} ·{" "}
              {active.study.study_date ? formatDatePtBr(active.study.study_date) : "—"}
            </p>

            <div className="mt-4 flex items-center gap-1 rounded-full border border-background-200 bg-background-100/50 p-1">
              {([
                ["existing", "Paciente existente"],
                ["new", "Criar novo paciente"],
              ] as [LinkTab, string][]).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setLinkTab(key)}
                  className={`flex-1 whitespace-nowrap rounded-full px-3 py-1.5 text-xs font-medium ${
                    linkTab === key ? "bg-primary-500 text-background-50" : "text-foreground-600 hover:bg-background-100"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            {linkTab === "existing" ? (
              <div className="mt-4">
                <label className="mb-1 block text-xs font-semibold text-foreground-600">Buscar paciente</label>
                <div className="relative">
                  <i className="ri-search-line absolute left-3 top-1/2 -translate-y-1/2 text-sm text-foreground-400" />
                  <input
                    type="text"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Nome ou prontuário…"
                    className="w-full rounded-md border border-background-200 bg-background-50 py-2 pl-9 pr-3 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
                  />
                </div>
                {active.candidates.length > 0 && (
                  <div className="mt-3 rounded-md border border-accent-200 bg-accent-50/60 p-3">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-accent-700">
                      Sugestões do motor de correspondência
                    </p>
                    <ul className="mt-1.5 space-y-1">
                      {active.candidates.map((c) => (
                        <li key={c.patientId} className="text-xs text-foreground-700">
                          <span className="font-medium">{c.patientName}</span> · {c.confidence}% ·{" "}
                          {c.reasons.join(", ")}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                <p className="mt-2 text-[11px] text-foreground-400">
                  Confirme manualmente antes de associar.
                </p>
                <ul className="mt-2 space-y-2">
                  {patientsState.loading ? (
                    <li className="rounded-md border border-background-200 p-3 text-xs text-foreground-500">
                      Carregando…
                    </li>
                  ) : suggestions.length === 0 ? (
                    <li className="rounded-md border border-background-200 p-3 text-xs text-foreground-500">
                      Nenhum paciente encontrado.
                    </li>
                  ) : (
                    suggestions.map((p) => (
                      <li key={p.id}>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void confirmLink(p, 90)}
                          className="flex w-full items-center gap-3 rounded-md border border-background-200 bg-background-50 p-3 text-left transition-colors hover:border-primary-300 hover:bg-primary-50/50 disabled:opacity-50"
                        >
                          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary-100 text-xs font-bold text-primary-700">
                            {p.name.split(" ").map((n) => n[0]).slice(0, 2).join("")}
                          </span>
                          <span className="min-w-0 flex-1">
                            <span className="block text-sm font-medium text-foreground-900">{p.name}</span>
                            <span className="block text-xs text-foreground-500">
                              {p.medical_record_number || p.id} · Nasc. {formatDatePtBr(p.dob)} ·{" "}
                              {ageFromDob(p.dob) ?? "—"}a
                            </span>
                          </span>
                          <i className="ri-arrow-right-line text-foreground-400" />
                        </button>
                      </li>
                    ))
                  )}
                </ul>
              </div>
            ) : (
              <div className="mt-4 space-y-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-foreground-600">Nome completo</label>
                  <input
                    type="text"
                    value={createForm.name}
                    onChange={(e) => setCreateForm((f) => ({ ...f, name: e.target.value }))}
                    className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-foreground-600">Data de nascimento</label>
                    <input
                      type="date"
                      value={createForm.dob}
                      onChange={(e) => setCreateForm((f) => ({ ...f, dob: e.target.value }))}
                      className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-foreground-600">Sexo</label>
                    <select
                      value={createForm.sex}
                      onChange={(e) => setCreateForm((f) => ({ ...f, sex: e.target.value }))}
                      className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
                    >
                      <option value="F">Feminino</option>
                      <option value="M">Masculino</option>
                    </select>
                  </div>
                </div>
                <p className="rounded-md bg-background-100 p-3 text-[11px] text-foreground-500">
                  Dados pré-preenchidos a partir do equipamento. Revise antes de salvar.
                </p>
              </div>
            )}

            {error && <p className="mt-3 text-xs text-rose-600">{error}</p>}

            <div className="mt-5 flex items-center justify-between">
              <button
                type="button"
                onClick={() => setModal("ignore")}
                className="whitespace-nowrap text-sm font-medium text-rose-600 hover:text-rose-700"
              >
                <i className="ri-archive-line mr-1" /> Arquivar
              </button>
              <div className="flex items-center gap-2">
                <button type="button" onClick={closeModal} className="whitespace-nowrap rounded-md border border-background-200 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100">
                  Cancelar
                </button>
                {linkTab === "new" && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleCreateAndLink()}
                    className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600 disabled:opacity-50"
                  >
                    {busy ? "Salvando…" : "Criar e associar"}
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Modal: Arquivar */}
      {modal === "ignore" && active && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-foreground-950/40" onClick={closeModal} />
          <div className="relative w-full max-w-md rounded-xl bg-background-50 p-6">
            <h3 className="text-base font-bold text-foreground-950">Arquivar Estudo</h3>
            <p className="mt-1 text-xs text-foreground-500">
              O estudo sai da fila de correspondência. A ação fica registrada na auditoria.
            </p>
            <div className="mt-4">
              <label className="mb-1 block text-xs font-semibold text-foreground-600">Motivo</label>
              <select
                value={ignoreReason}
                onChange={(e) => setIgnoreReason(e.target.value)}
                className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
              >
                {ignoreReasons.map((r) => (
                  <option key={r}>{r}</option>
                ))}
              </select>
            </div>
            {error && <p className="mt-3 text-xs text-rose-600">{error}</p>}
            <div className="mt-5 flex justify-end gap-2">
              <button type="button" onClick={() => setModal("link")} className="whitespace-nowrap rounded-md border border-background-200 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100">
                Voltar
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleArchive()}
                className="whitespace-nowrap rounded-md bg-rose-600 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-rose-700 disabled:opacity-50"
              >
                {busy ? "Arquivando…" : "Confirmar e arquivar"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}