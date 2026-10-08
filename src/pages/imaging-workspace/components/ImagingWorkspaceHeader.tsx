import { Link } from "react-router-dom";
import { ageFromDob, formatDatePtBr } from "@/lib/clinicalIds";
import type { Patient } from "@/types/clinical";

/**
 * Dados mínimos confirmados pelo Gateway (id sempre real). Os demais campos
 * só existem quando há enriquecimento demográfico local disponível — nunca
 * são inferidos ou fabricados quando ausentes.
 */
type HeaderPatient = Pick<Patient, "id"> & Partial<Omit<Patient, "id">>;

interface ImagingWorkspaceHeaderProps {
  patient: HeaderPatient;
  organizationLabel?: string | null;
  /** Contagem de Exam (cadastro legado). null = sem fonte canônica → contador omitido. */
  examCount: number | null;
  studyCount: number;
  imageCount: number;
  refreshing?: boolean;
  onRefresh: () => void;
}

/**
 * Header compacto do Clinical Imaging Workspace.
 * Apenas dados reais do paciente — sem inferir sexo, idade ou unidade.
 */
export default function ImagingWorkspaceHeader({
  patient,
  organizationLabel,
  examCount,
  studyCount,
  imageCount,
  refreshing = false,
  onRefresh,
}: ImagingWorkspaceHeaderProps) {
  const age = ageFromDob(patient.dob);
  const displayName = patient.name?.trim() || "Nome não disponível";
  const initials = patient.name
    ? patient.name
        .split(" ")
        .map((n) => n[0])
        .slice(0, 2)
        .join("")
    : "—";

  const facts = [
    {
      icon: "ri-fingerprint-line",
      label: "Prontuário",
      value: patient.medical_record_number || patient.id.slice(0, 12),
    },
    {
      icon: "ri-cake-2-line",
      label: "Nascimento",
      value: patient.dob ? formatDatePtBr(patient.dob) : "Não informado",
    },
    {
      icon: "ri-user-line",
      label: "Idade / Sexo",
      value: `${age !== null ? `${age} anos` : "—"} · ${
        patient.sex === "F" ? "Feminino" : patient.sex === "M" ? "Masculino" : "Não informado"
      }`,
    },
  ];

  return (
    <header className="flex flex-col gap-3 border-b border-background-200 bg-background-50 px-3 py-2.5 md:px-4 lg:flex-row lg:items-center lg:justify-between">
      <div className="flex min-w-0 items-center gap-3">
        <Link
          to={`/patients/${patient.id}`}
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-foreground-500 transition-colors hover:bg-background-100"
          title="Voltar ao prontuário"
        >
          <i className="ri-arrow-left-line text-lg" />
        </Link>

        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary-500 text-xs font-bold text-background-50">
          {initials}
        </span>

        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <h1 className="truncate font-heading text-base font-bold text-foreground-950">
              {displayName}
            </h1>
            <span className="hidden shrink-0 rounded-full bg-secondary-100 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-secondary-800 sm:inline">
              Clinical Imaging Workspace
            </span>
          </div>
          <dl className="mt-0.5 flex flex-wrap items-center gap-x-4 gap-y-0.5">
            {facts.map((f) => (
              <div key={f.label} className="flex items-center gap-1.5">
                <i className={`${f.icon} text-[11px] text-foreground-400`} />
                <dt className="sr-only">{f.label}</dt>
                <dd className="text-[11px] text-foreground-600">{f.value}</dd>
              </div>
            ))}
            {organizationLabel && (
              <div className="flex items-center gap-1.5">
                <i className="ri-building-2-line text-[11px] text-foreground-400" />
                <dd className="text-[11px] text-foreground-600">{organizationLabel}</dd>
              </div>
            )}
          </dl>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 lg:justify-end">
        <div className="flex items-center gap-3 rounded-md border border-background-200 bg-background-50 px-3 py-1.5">
          {[
            ...(examCount === null ? [] : [{ label: "Exames", value: examCount }]),
            { label: "Estudos", value: studyCount },
            { label: "Imagens", value: imageCount },
          ].map((s) => (
            <div key={s.label} className="flex items-baseline gap-1">
              <span className="text-sm font-bold text-foreground-950">{s.value}</span>
              <span className="text-[10px] uppercase tracking-wider text-foreground-400">{s.label}</span>
            </div>
          ))}
        </div>

        <button
          type="button"
          onClick={onRefresh}
          disabled={refreshing}
          className="flex h-8 items-center gap-1.5 whitespace-nowrap rounded-md border border-background-300 bg-background-50 px-3 text-xs font-medium text-foreground-700 transition-colors hover:bg-background-100 disabled:opacity-50"
        >
          <i className={`ri-refresh-line ${refreshing ? "animate-spin" : ""}`} /> Atualizar
        </button>
      </div>
    </header>
  );
}