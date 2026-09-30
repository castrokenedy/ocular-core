import { useState, type FormEvent } from "react";
import Modal from "./Modal";
import { registerConnector } from "@/services/connectors.service";
import { toUserMessage } from "@/lib/errors";

interface RegisterConnectorModalProps {
  open: boolean;
  onClose: () => void;
  onRegistered: () => void;
}

const inputClass =
  "w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 placeholder:text-foreground-400 focus:border-primary-400 focus:outline-none";

export default function RegisterConnectorModal({
  open,
  onClose,
  onRegistered,
}: RegisterConnectorModalProps) {
  const [name, setName] = useState("");
  const [siteId, setSiteId] = useState("");
  const [unitName, setUnitName] = useState("");
  const [version, setVersion] = useState("1.0.0");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  function reset() {
    setName("");
    setSiteId("");
    setUnitName("");
    setVersion("1.0.0");
    setError(null);
    setToken(null);
    setCopied(false);
  }

  function close() {
    reset();
    onClose();
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!name.trim()) {
      setError("Informe o nome do conector.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const { issued } = await registerConnector({ name, siteId, unitName, version });
      setToken(issued.token);
      onRegistered();
    } catch (err) {
      setError(toUserMessage(err, "Não foi possível registrar o conector. Tente novamente."));
    } finally {
      setBusy(false);
    }
  }

  async function copyToken() {
    if (!token) return;
    try {
      await navigator.clipboard.writeText(token);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={close}
      title={token ? "Credencial emitida" : "Registrar conector"}
      subtitle={
        token
          ? "Guarde este token — ele não será exibido novamente."
          : "Crie um agente de ingestão on-premises para a clínica"
      }
    >
      {token ? (
        <div className="space-y-4">
          <div className="rounded-md border border-background-200 bg-background-100 p-3">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-foreground-400">
              Token de ingestão
            </p>
            <div className="mt-2 flex items-center gap-2">
              <code className="min-w-0 flex-1 truncate rounded bg-background-50 px-3 py-2 font-mono text-xs text-foreground-800">
                {token}
              </code>
              <button
                type="button"
                onClick={copyToken}
                className="whitespace-nowrap rounded-md border border-background-200 bg-background-50 px-3 py-2 text-xs font-semibold text-foreground-700 hover:bg-background-100"
              >
                {copied ? "Copiado" : "Copiar"}
              </button>
            </div>
          </div>
          <p className="text-xs leading-relaxed text-foreground-500">
            O conector usa este token para se autenticar no Ocular Gateway. Se a credencial for
            revogada, ela deixa de ser aceita imediatamente.
          </p>
          <div className="flex justify-end">
            <button
              type="button"
              onClick={close}
              className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
            >
              Concluir
            </button>
          </div>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-foreground-600">
              Nome do conector *
            </label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Ex.: Connector Recepção — Unidade Sul"
              className={inputClass}
            />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-foreground-600">Site ID</label>
              <input
                value={siteId}
                onChange={(e) => setSiteId(e.target.value)}
                placeholder="site-sul"
                className={inputClass}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-foreground-600">Unidade</label>
              <input
                value={unitName}
                onChange={(e) => setUnitName(e.target.value)}
                placeholder="Unidade Sul"
                className={inputClass}
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-foreground-600">Versão</label>
            <input value={version} onChange={(e) => setVersion(e.target.value)} className={inputClass} />
          </div>

          {error && <p className="text-sm text-rose-600">{error}</p>}

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={close}
              className="whitespace-nowrap rounded-md border border-background-200 bg-background-50 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={busy}
              className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600 disabled:opacity-60"
            >
              {busy ? "Registrando…" : "Registrar conector"}
            </button>
          </div>
        </form>
      )}
    </Modal>
  );
}