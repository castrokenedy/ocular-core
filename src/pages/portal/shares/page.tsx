import { useState } from "react";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { portalShares } from "@/mocks/patientPortal";

export default function PortalShares() {
  const [shares, setShares] = useState(portalShares);
  const [toast, setToast] = useState<string | null>(null);

  function revoke(id: string, recipient: string) {
    setShares((prev) => prev.map((s) => (s.id === id ? { ...s, status: "Revogado" as const } : s)));
    setToast(`Acesso de ${recipient} revogado.`);
    setTimeout(() => setToast(null), 2500);
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-heading text-2xl font-bold text-foreground-950">Compartilhamentos</h1>
        <p className="mt-1 text-sm text-foreground-500">
          Com quem você autorizou o compartilhamento dos seus dados.
        </p>
      </div>

      {toast && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <i className="ri-checkbox-circle-line text-lg" />
          {toast}
        </div>
      )}

      <div className="space-y-4">
        {shares.map((s) => (
          <Card key={s.id}>
            <div className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center">
              <div className="flex items-start gap-3">
                <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-background-100 text-foreground-500">
                  <i className="ri-shield-user-line text-xl" />
                </span>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-semibold text-foreground-900">{s.recipient}</p>
                    <Badge tone={s.status === "Ativo" ? "success" : s.status === "Expirado" ? "warning" : "neutral"}>
                      {s.status}
                    </Badge>
                  </div>
                  <p className="mt-0.5 text-xs text-foreground-500">{s.purpose}</p>
                  <p className="mt-1 text-xs text-foreground-400">
                    Concedido em {s.grantedDate} · Válido até {s.expiresDate}
                  </p>
                </div>
              </div>
              {s.status === "Ativo" && (
                <button
                  type="button"
                  onClick={() => revoke(s.id, s.recipient)}
                  className="shrink-0 whitespace-nowrap rounded-md border border-background-200 bg-background-50 px-4 py-2 text-sm font-medium text-rose-600 hover:bg-rose-50"
                >
                  <i className="ri-forbid-line mr-1" /> Revogar acesso
                </button>
              )}
            </div>
          </Card>
        ))}
      </div>

      <p className="rounded-lg bg-background-100 p-4 text-xs leading-relaxed text-foreground-500">
        Você controla o acesso aos seus dados. Ao revogar, o destinatário deixa de poder visualizar seus exames e laudos imediatamente, mesmo antes do prazo de validade.
      </p>
    </div>
  );
}