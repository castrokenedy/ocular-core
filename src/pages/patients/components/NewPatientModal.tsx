import { useState } from "react";
import type { FormEvent } from "react";
import { createPatient } from "@/services/patients.service";
import { toUserMessage } from "@/lib/errors";
import type { Patient } from "@/types/clinical";

interface NewPatientModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: (patient: Patient) => void;
  onOpenPatient: (id: string) => void;
}

export default function NewPatientModal({
  open,
  onClose,
  onCreated,
  onOpenPatient,
}: NewPatientModalProps) {
  const [name, setName] = useState("");
  const [dob, setDob] = useState("");
  const [sex, setSex] = useState<"F" | "M">("F");
  const [status, setStatus] = useState<"Novo" | "Ativo" | "Retorno">("Novo");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const reset = () => {
    setName("");
    setDob("");
    setSex("F");
    setStatus("Novo");
    setEmail("");
    setPhone("");
    setNotes("");
    setError(null);
  };

  const persist = async (openAfter: boolean) => {
    setError(null);
    if (!name.trim()) {
      setError("Informe o nome do paciente.");
      return;
    }
    setSaving(true);
    try {
      const patient = await createPatient({
        name: name.trim(),
        dob: dob || null,
        sex,
        status,
        email: email || null,
        phone: phone || null,
        notes: notes || null,
      });
      reset();
      onClose();
      if (openAfter) onOpenPatient(patient.id);
      else onCreated(patient);
    } catch (err) {
      setError(toUserMessage(err, "Não foi possível criar o paciente. Tente novamente."));
    } finally {
      setSaving(false);
    }
  };

  const handleSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    void persist(false);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-lg border border-background-200 bg-background-50 p-6">
        <div className="mb-5 flex items-start justify-between">
          <div>
            <h2 className="text-lg font-bold text-foreground-950">Novo Paciente</h2>
            <p className="mt-1 text-sm text-foreground-500">
              Cadastre um novo paciente no núcleo clínico.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 items-center justify-center rounded-md text-foreground-500 hover:bg-background-100"
            aria-label="Fechar"
          >
            <i className="ri-close-line text-lg" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="mb-1 block text-sm font-medium text-foreground-700">
              Nome completo
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Ex.: Maria Oliveira"
              className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 placeholder:text-foreground-400 focus:border-primary-400 focus:outline-none"
              required
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-sm font-medium text-foreground-700">
                Data de nascimento
              </label>
              <input
                type="date"
                value={dob}
                onChange={(e) => setDob(e.target.value)}
                className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-foreground-700">Sexo</label>
              <select
                value={sex}
                onChange={(e) => setSex(e.target.value as "F" | "M")}
                className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
              >
                <option value="F">Feminino</option>
                <option value="M">Masculino</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-sm font-medium text-foreground-700">
                E-mail (opcional)
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-foreground-700">
                Telefone (opcional)
              </label>
              <input
                type="text"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-foreground-700">Status</label>
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value as "Novo" | "Ativo" | "Retorno")}
              className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
            >
              <option value="Novo">Novo</option>
              <option value="Ativo">Ativo</option>
              <option value="Retorno">Retorno</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-foreground-700">
              Observações (opcional)
            </label>
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              rows={2}
              maxLength={500}
              className="w-full resize-none rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
            />
          </div>

          {error && (
            <p className="rounded-md bg-rose-100 px-3 py-2 text-sm text-rose-700">{error}</p>
          )}

          <div className="flex flex-col justify-end gap-2 pt-2 sm:flex-row">
            <button
              type="button"
              onClick={onClose}
              disabled={saving}
              className="whitespace-nowrap rounded-md border border-background-200 px-4 py-2 text-sm font-medium text-foreground-600 hover:bg-background-100 disabled:opacity-50"
            >
              Cancelar
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={() => void persist(true)}
              className="whitespace-nowrap rounded-md border border-background-300 px-4 py-2 text-sm font-semibold text-foreground-700 hover:bg-background-100 disabled:opacity-60"
            >
              {saving ? "Salvando…" : "Salvar e abrir prontuário"}
            </button>
            <button
              type="submit"
              disabled={saving}
              className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600 disabled:opacity-60"
            >
              {saving ? "Salvando…" : "Salvar"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}