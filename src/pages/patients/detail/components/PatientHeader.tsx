import { useEffect, useRef, useState } from "react";
import Badge from "@/components/base/Badge";
import { ageFromDob, formatDatePtBr } from "@/lib/clinicalIds";
import type { Patient } from "@/types/clinical";

const statusTone: Record<string, "success" | "accent" | "secondary"> = {
  Ativo: "success",
  Retorno: "accent",
  Novo: "secondary",
};

interface PatientHeaderProps {
  patient: Patient;
  onNewExam: () => void;
  onRefresh: () => void;
}

export default function PatientHeader({ patient, onNewExam, onRefresh }: PatientHeaderProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function onClick(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  const meta = [
    {
      icon: "ri-cake-2-line",
      value: patient.dob ? `${ageFromDob(patient.dob) ?? "—"} anos` : "—",
      hint: patient.sex === "F" ? "Feminino" : patient.sex === "M" ? "Masculino" : "Sexo não informado",
    },
    {
      icon: "ri-fingerprint-line",
      value: patient.medical_record_number || patient.id,
      hint: "Prontuário",
      mono: true,
    },
    { icon: "ri-calendar-line", value: patient.last_exam || "—", hint: "Último exame" },
    { icon: "ri-file-list-3-line", value: String(patient.exam_count ?? 0), hint: "Exames" },
  ];

  return (
    <div className="mb-6 overflow-hidden rounded-xl border border-background-200 bg-gradient-to-br from-primary-50/80 via-background-50 to-accent-50/50">
      <div className="flex flex-col gap-5 p-5 lg:flex-row lg:items-start lg:justify-between lg:p-6">
        <div className="flex items-start gap-4">
          <span className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-primary-500 to-accent-500 text-xl font-bold text-background-50">
            {patient.name.split(" ").map((n) => n[0]).slice(0, 2).join("")}
          </span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-heading text-xl font-bold text-foreground-950">{patient.name}</h2>
              <Badge tone={statusTone[patient.status] ?? "secondary"} dot>
                {patient.status}
              </Badge>
            </div>

            {patient.notes && (
              <p className="mt-1.5 max-w-xl text-xs text-foreground-500">{patient.notes}</p>
            )}

            <dl className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2">
              {meta.map((m) => (
                <div key={m.hint} className="flex items-center gap-2">
                  <span className="flex h-7 w-7 items-center justify-center rounded-md bg-background-100 text-foreground-400">
                    <i className={`${m.icon} text-sm`} />
                  </span>
                  <div>
                    <dt className="text-[10px] font-semibold uppercase tracking-wider text-foreground-400">
                      {m.hint}
                    </dt>
                    <dd className={`text-sm font-semibold text-foreground-900 ${m.mono ? "font-mono text-xs" : ""}`}>
                      {m.value}
                    </dd>
                  </div>
                </div>
              ))}
            </dl>

            <p className="mt-3 text-[11px] text-foreground-400">
              Cadastrado em {formatDatePtBr(patient.created_at)}
            </p>
          </div>
        </div>

        <div className="flex flex-col items-stretch gap-3 lg:items-end">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={onNewExam}
              className="whitespace-nowrap rounded-md border border-background-300 bg-background-50 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
            >
              <i className="ri-add-circle-line mr-1.5" /> Novo Exame
            </button>
            <div className="relative" ref={menuRef}>
              <button
                type="button"
                onClick={() => setMenuOpen((v) => !v)}
                className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
              >
                <i className="ri-more-2-fill mr-1.5" /> Ações
                <i className={`ri-arrow-down-s-line ml-1 transition-transform ${menuOpen ? "rotate-180" : ""}`} />
              </button>
              {menuOpen && (
                <div className="absolute right-0 z-20 mt-2 w-56 overflow-hidden rounded-lg border border-background-200 bg-background-50">
                  {[
                    { icon: "ri-refresh-line", label: "Atualizar dados", onClick: onRefresh },
                    { icon: "ri-file-copy-line", label: "Solicitar prontuário", onClick: undefined },
                    { icon: "ri-time-line", label: "Agendar retorno", onClick: undefined },
                  ].map((a) => (
                    <button
                      key={a.label}
                      type="button"
                      onClick={() => {
                        setMenuOpen(false);
                        a.onClick?.();
                      }}
                      className="flex w-full items-center gap-2.5 whitespace-nowrap px-3.5 py-2.5 text-left text-sm text-foreground-700 transition-colors hover:bg-background-100"
                    >
                      <i className={`${a.icon} text-base text-foreground-400`} />
                      {a.label}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}