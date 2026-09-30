// Geração de identificadores clínicos amigáveis.
// O ID interno continua sendo um identificador técnico; o número de prontuário
// (medical_record_number) é o identificador exibido na interface (ex.: OC-000184).

export function newInternalId(prefix: string): string {
  const rand =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID().replace(/-/g, "").slice(0, 12)
      : Math.random().toString(36).slice(2, 14);
  return `${prefix}-${rand.toUpperCase()}`;
}

export function newMedicalRecordNumber(): string {
  const n = Math.floor(100000 + Math.random() * 899999);
  return `OC-${String(n).padStart(6, "0")}`;
}

export function newExamId(): string {
  return newInternalId("EX");
}

export function newReportId(): string {
  return newInternalId("R");
}

export function formatDateTimePtBr(value?: string | null): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatDatePtBr(value?: string | null): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}

export function ageFromDob(dob?: string | null): number | null {
  if (!dob) return null;
  const d = new Date(dob);
  if (Number.isNaN(d.getTime())) return null;
  return Math.floor((Date.now() - d.getTime()) / (365.25 * 24 * 3600 * 1000));
}