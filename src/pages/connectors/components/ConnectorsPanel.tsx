import { useState } from "react";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { useConnectors } from "@/hooks/useConnectors";
import { revokeConnector } from "@/services/connectors.service";
import { connectorHealth } from "@/lib/connectorStatus";
import { formatDateTimePtBr } from "@/lib/clinicalIds";
import { toUserMessage } from "@/lib/errors";
import type { Connector } from "@/types/connector";
import RegisterConnectorModal from "./RegisterConnectorModal";
import CredentialsModal from "./CredentialsModal";

interface ConnectorsPanelProps {
  onOpenSimulator: () => void;
}

export default function ConnectorsPanel({ onOpenSimulator }: ConnectorsPanelProps) {
  const { data, loading, error, reload } = useConnectors();
  const [registerOpen, setRegisterOpen] = useState(false);
  const [credentialConnector, setCredentialConnector] = useState<Connector | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const connectors = data ?? [];

  async function handleRevoke(connector: Connector) {
    setBusyId(connector.id);
    setMessage(null);
    try {
      await revokeConnector(connector.id);
      reload();
    } catch (err) {
      setMessage(toUserMessage(err, "Não foi possível revogar o conector."));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-foreground-500">
          Agentes on-premises que enviam estudos para o Ocular Gateway. A autenticação é
          validada no backend.
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onOpenSimulator}
            className="whitespace-nowrap rounded-md border border-background-200 bg-background-50 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
          >
            <i className="ri-terminal-box-line mr-1.5" /> Simulador do Connector
          </button>
          <button
            type="button"
            onClick={() => setRegisterOpen(true)}
            className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
          >
            <i className="ri-add-line mr-1.5" /> Registrar conector
          </button>
        </div>
      </div>

      {message && (
        <div className="rounded-md bg-rose-100 px-4 py-2.5 text-sm text-rose-700">{message}</div>
      )}

      {loading ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {Array.from({ length: 2 }).map((_, i) => (
            <div key={i} className="h-44 animate-pulse rounded-lg bg-background-100" />
          ))}
        </div>
      ) : error ? (
        <Card className="flex flex-col items-center justify-center px-5 py-16 text-center">
          <i className="ri-error-warning-line mb-3 text-3xl text-foreground-400" />
          <p className="text-sm text-foreground-600">{error}</p>
          <button
            type="button"
            onClick={reload}
            className="mt-4 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
          >
            Tentar novamente
          </button>
        </Card>
      ) : connectors.length === 0 ? (
        <Card className="flex flex-col items-center justify-center px-5 py-16 text-center">
          <i className="ri-router-line mb-3 text-3xl text-foreground-300" />
          <p className="text-sm text-foreground-600">Nenhum conector registrado.</p>
          <p className="mt-1 max-w-md text-xs text-foreground-500">
            Registre um conector para preparar a ingestão de estudos na clínica.
          </p>
          <button
            type="button"
            onClick={() => setRegisterOpen(true)}
            className="mt-4 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
          >
            <i className="ri-add-line mr-1.5" /> Registrar conector
          </button>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {connectors.map((c) => {
            const health = connectorHealth(c);
            const revoked = c.status === "revoked";
            return (
              <Card key={c.id}>
                <div className="flex items-start gap-4 p-5">
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-background-100 text-foreground-600">
                    <i className="ri-router-line text-lg" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="truncate text-sm font-semibold text-foreground-950">{c.name}</h3>
                      <Badge tone={health.tone} dot>
                        {health.label}
                      </Badge>
                    </div>
                    <p className="mt-0.5 text-xs text-foreground-500">
                      {c.unit_name || "Unidade não informada"}
                      {c.site_id ? ` · ${c.site_id}` : ""} · v{c.version ?? "—"}
                    </p>
                    <p className="mt-0.5 text-[11px] text-foreground-400">
                      Último heartbeat: {formatDateTimePtBr(c.last_seen_at)}
                    </p>

                    <div className="mt-3 grid grid-cols-3 gap-3">
                      <div className="rounded-md bg-background-100 px-3 py-2">
                        <p className="text-[10px] uppercase tracking-wide text-foreground-400">Fila</p>
                        <p className="text-sm font-semibold text-foreground-800">{c.queue_depth ?? 0}</p>
                      </div>
                      <div className="rounded-md bg-background-100 px-3 py-2">
                        <p className="text-[10px] uppercase tracking-wide text-foreground-400">
                          Equip.
                        </p>
                        <p className="text-sm font-semibold text-foreground-800">
                          {c.devices_detected ?? 0}
                        </p>
                      </div>
                      <div className="rounded-md bg-background-100 px-3 py-2">
                        <p className="text-[10px] uppercase tracking-wide text-foreground-400">
                          Disco
                        </p>
                        <p className="text-sm font-semibold text-foreground-800">
                          {c.disk_usage != null ? `${c.disk_usage}%` : "—"}
                        </p>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 border-t border-background-200 px-5 py-3">
                  <button
                    type="button"
                    onClick={() => setCredentialConnector(c)}
                    className="whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-foreground-700 hover:bg-background-100 hover:text-primary-600"
                  >
                    <i className="ri-key-2-line mr-1" /> Credenciais
                  </button>
                  {!revoked && (
                    <button
                      type="button"
                      onClick={() => handleRevoke(c)}
                      disabled={busyId === c.id}
                      className="ml-auto whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-semibold text-rose-600 hover:bg-rose-50 disabled:opacity-50"
                    >
                      <i className="ri-forbid-2-line mr-1" /> Revogar
                    </button>
                  )}
                </div>
              </Card>
            );
          })}
        </div>
      )}

      <RegisterConnectorModal
        open={registerOpen}
        onClose={() => setRegisterOpen(false)}
        onRegistered={reload}
      />
      <CredentialsModal
        connector={credentialConnector}
        onClose={() => setCredentialConnector(null)}
        onChanged={reload}
      />
    </div>
  );
}