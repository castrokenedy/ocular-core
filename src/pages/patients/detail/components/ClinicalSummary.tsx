import Card, { CardHeader } from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { formatDatePtBr, ageFromDob } from "@/lib/clinicalIds";
import type { Patient } from "@/types/clinical";

const statusTone: Record<string, "success" | "accent" | "secondary"> = {
  Ativo: "success",
  Retorno: "accent",
  Novo: "secondary",
};

export default function ClinicalSummary({
  patient,
  examsCount,
}: {
  patient: Patient;
  examsCount: number;
}) {
  const rows = [
    { label: "Nome completo", value: patient.name },
    { label: "Prontuário", value: patient.medical_record_number || patient.id },
    {
      label: "Nascimento",
      value: patient.dob ? `${formatDatePtBr(patient.dob)} (${ageFromDob(patient.dob) ?? "—"} anos)` : "—",
    },
    { label: "Sexo", value: patient.sex === "F" ? "Feminino" : patient.sex === "M" ? "Masculino" : "—" },
    { label: "E-mail", value: patient.email || "—" },
    { label: "Telefone", value: patient.phone || "—" },
    { label: "Exames registrados", value: String(examsCount) },
  ];

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <Card className="lg:col-span-2">
        <CardHeader title="Resumo Clínico" subtitle="Dados cadastrais do paciente" />
        <div className="grid grid-cols-1 gap-x-6 gap-y-4 p-5 sm:grid-cols-2">
          {rows.map((r) => (
            <div key={r.label}>
              <p className="text-xs text-foreground-500">{r.label}</p>
              <p className="mt-0.5 text-sm font-medium text-foreground-900">{r.value}</p>
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <CardHeader title="Observações" subtitle="Notas clínicas" />
        <div className="p-5">
          <div className="mb-3 flex items-center gap-2">
            <Badge tone={statusTone[patient.status] ?? "secondary"} dot>
              {patient.status}
            </Badge>
            <span className="text-xs text-foreground-400">
              desde {formatDatePtBr(patient.created_at)}
            </span>
          </div>
          {patient.notes ? (
            <p className="text-sm leading-relaxed text-foreground-700">{patient.notes}</p>
          ) : (
            <p className="text-sm text-foreground-400">Nenhuma observação clínica registrada.</p>
          )}
        </div>
      </Card>
    </div>
  );
}