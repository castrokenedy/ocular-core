import { useState } from "react";

interface SignatureModalProps {
  patient: string;
  reportId: string;
  physician: string;
  crm: string;
  onCancel: () => void;
  onConfirm: () => void;
}

export default function SignatureModal({ patient, reportId, physician, crm, onCancel, onConfirm }: SignatureModalProps) {
  const [confirmPin, setConfirmPin] = useState("");
  const [error, setError] = useState("");

  const now = new Date();
  const formatted = now.toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

  function handleConfirm() {
    if (confirmPin.trim().length < 4) {
      setError("Informe o PIN de 4 dígitos para confirmar a assinatura.");
      return;
    }
    setError("");
    onConfirm();
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-foreground-950/40" onClick={onCancel} />
      <div className="relative w-full max-w-md rounded-lg border border-background-200 bg-background-50">
        <div className="flex items-center justify-between border-b border-background-200 px-5 py-4">
          <div>
            <h3 className="text-base font-bold text-foreground-950">Confirmar Assinatura Digital</h3>
            <p className="text-xs text-foreground-500">Revise os dados antes de assinar eletronicamente.</p>
          </div>
          <button
            type="button"
            onClick={onCancel}
            className="flex h-8 w-8 items-center justify-center rounded-md text-foreground-500 hover:bg-background-100"
          >
            <i className="ri-close-line text-lg" />
          </button>
        </div>

        <div className="space-y-4 p-5">
          <div className="space-y-2 rounded-md border border-background-200 bg-background-50 p-3">
            {[
              { label: "Laudo", value: reportId },
              { label: "Paciente", value: patient },
              { label: "Médico responsável", value: physician },
              { label: "CRM", value: crm },
              { label: "Certificado digital", value: "e-CPF · ICP-Brasil (AC SERPRO RFB v5)" },
              { label: "Data e hora", value: formatted },
            ].map((r) => (
              <div key={r.label} className="flex items-start justify-between gap-4 text-sm">
                <span className="shrink-0 text-foreground-500">{r.label}</span>
                <span className="text-right font-medium text-foreground-900">{r.value}</span>
              </div>
            ))}
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-foreground-600">PIN do certificado digital</label>
            <input
              type="password"
              value={confirmPin}
              onChange={(e) => setConfirmPin(e.target.value)}
              maxLength={6}
              inputMode="numeric"
              placeholder="••••"
              className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
            />
            {error && <p className="mt-1.5 text-xs text-rose-600">{error}</p>}
          </div>

          <p className="text-xs leading-relaxed text-foreground-500">
            Ao confirmar, você assina este laudo com validade jurídica conforme a MP 2.200-2/2001 (ICP-Brasil). Esta ação será registrada no histórico de auditoria.
          </p>
        </div>

        <div className="flex items-center justify-end gap-2 border-t border-background-200 px-5 py-4">
          <button
            type="button"
            onClick={onCancel}
            className="whitespace-nowrap rounded-md border border-background-200 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
          >
            Cancelar
          </button>
          <button
            type="button"
            onClick={handleConfirm}
            className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
          >
            <i className="ri-pen-nib-line mr-1.5" /> Confirmar Assinatura
          </button>
        </div>
      </div>
    </div>
  );
}