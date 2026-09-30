import {
  createContext,
  useCallback,
  useContext,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";

const SUBMIT_ADDR = "https://readdy.ai/api/form/da56ol30muk3qhp2ts4g";

type DemoCtx = { openDemo: () => void };
const DemoModalContext = createContext<DemoCtx>({ openDemo: () => {} });

export function useDemoModal() {
  return useContext(DemoModalContext);
}

export function DemoModalProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const openDemo = useCallback(() => setOpen(true), []);
  return (
    <DemoModalContext.Provider value={{ openDemo }}>
      {children}
      <RequestDemoModal open={open} onClose={() => setOpen(false)} />
    </DemoModalContext.Provider>
  );
}

function RequestDemoModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [status, setStatus] = useState<"idle" | "sending" | "success" | "error">("idle");
  const [errorMsg, setErrorMsg] = useState("");

  if (!open) return null;

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    const formData = new FormData(form);

    const honeypot = (formData.get("company_alt") as string || "").trim();
    if (honeypot) {
      setStatus("success");
      form.reset();
      return;
    }
    formData.delete("company_alt");

    setStatus("sending");
    setErrorMsg("");

    const params = new URLSearchParams();
    formData.forEach((value, key) => {
      if (typeof value === "string") params.append(key, value);
    });

    try {
      const res = await fetch(SUBMIT_ADDR, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: params.toString(),
      });
      const responseText = await res.text();
      let parsed: Record<string, unknown> | null = null;
      try {
        parsed = JSON.parse(responseText) as Record<string, unknown>;
      } catch {
        parsed = null;
      }
      const meta = (parsed?.meta as Record<string, unknown>) ?? {};
      const serverMsg =
        (meta?.message as string) ||
        (parsed?.message as string) ||
        (meta?.detail as string) ||
        responseText ||
        "";
      const isSpam = /spam/i.test(serverMsg) || /form data is spam/i.test(serverMsg);

      if (res.ok && parsed?.code === "OK" && !isSpam) {
        setStatus("success");
        form.reset();
      } else {
        setStatus("error");
        setErrorMsg(serverMsg || "Não foi possível enviar sua solicitação. Tente novamente.");
      }
    } catch {
      setStatus("error");
      setErrorMsg("Erro de conexão. Verifique sua internet e tente novamente.");
    }
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label="Solicitar demonstração">
      <div className="absolute inset-0 bg-foreground-950/50 backdrop-blur-sm" onClick={onClose} />
      <div className="relative w-full max-w-lg overflow-hidden rounded-lg border border-background-200 bg-background-50">
        <div className="flex items-center justify-between border-b border-background-200 px-6 py-4">
          <div>
            <h3 className="font-heading text-lg font-bold text-foreground-950">Solicitar demonstração</h3>
            <p className="mt-0.5 text-xs text-foreground-500">Nossa equipe entra em contato para agendar.</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 items-center justify-center rounded-md text-foreground-400 hover:bg-background-100 hover:text-foreground-700"
            aria-label="Fechar"
          >
            <i className="ri-close-line text-lg" />
          </button>
        </div>

        {status === "success" ? (
          <div className="flex flex-col items-center px-6 py-14 text-center">
            <span className="flex h-14 w-14 items-center justify-center rounded-full bg-primary-100 text-primary-600">
              <i className="ri-check-line text-2xl" />
            </span>
            <h4 className="mt-5 font-heading text-xl font-bold text-foreground-950">Solicitação enviada</h4>
            <p className="mt-2 max-w-sm text-sm leading-relaxed text-foreground-500">
              Obrigado pelo interesse no Ocular. Em breve nossa equipe entrará em contato para
              agendar a demonstração.
            </p>
            <button
              type="button"
              onClick={onClose}
              className="mt-7 whitespace-nowrap rounded-md bg-primary-500 px-6 py-2.5 text-sm font-semibold text-background-50 hover:bg-primary-600"
            >
              Fechar
            </button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} data-readdy-form className="px-6 py-6">
            <div className="space-y-4">
              <div>
                <label htmlFor="demo-name" className="block text-sm font-medium text-foreground-700">
                  Nome completo
                </label>
                <input
                  id="demo-name"
                  name="name"
                  type="text"
                  required
                  placeholder="Seu nome"
                  className="mt-1.5 w-full rounded-md border border-background-300 bg-background-50 px-3 py-2.5 text-sm text-foreground-900 outline-none transition-colors placeholder:text-foreground-400 focus:border-primary-400 focus:ring-1 focus:ring-primary-400"
                />
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="demo-email" className="block text-sm font-medium text-foreground-700">
                    E-mail profissional
                  </label>
                  <input
                    id="demo-email"
                    name="email"
                    type="email"
                    required
                    placeholder="voce@clinica.com"
                    className="mt-1.5 w-full rounded-md border border-background-300 bg-background-50 px-3 py-2.5 text-sm text-foreground-900 outline-none transition-colors placeholder:text-foreground-400 focus:border-primary-400 focus:ring-1 focus:ring-primary-400"
                  />
                </div>
                <div>
                  <label htmlFor="demo-phone" className="block text-sm font-medium text-foreground-700">
                    Telefone
                  </label>
                  <input
                    id="demo-phone"
                    name="phone"
                    type="tel"
                    placeholder="(11) 90000-0000"
                    className="mt-1.5 w-full rounded-md border border-background-300 bg-background-50 px-3 py-2.5 text-sm text-foreground-900 outline-none transition-colors placeholder:text-foreground-400 focus:border-primary-400 focus:ring-1 focus:ring-primary-400"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="demo-company" className="block text-sm font-medium text-foreground-700">
                  Clínica / Instituição
                </label>
                <input
                  id="demo-company"
                  name="company"
                  type="text"
                  required
                  placeholder="Nome da clínica"
                  className="mt-1.5 w-full rounded-md border border-background-300 bg-background-50 px-3 py-2.5 text-sm text-foreground-900 outline-none transition-colors placeholder:text-foreground-400 focus:border-primary-400 focus:ring-1 focus:ring-primary-400"
                />
              </div>

              <div>
                <label htmlFor="demo-message" className="block text-sm font-medium text-foreground-700">
                  Como podemos ajudar? <span className="font-normal text-foreground-400">(opcional)</span>
                </label>
                <textarea
                  id="demo-message"
                  name="message"
                  rows={3}
                  maxLength={500}
                  placeholder="Conte um pouco sobre sua clínica, equipamentos e necessidades."
                  className="mt-1.5 w-full resize-none rounded-md border border-background-300 bg-background-50 px-3 py-2.5 text-sm text-foreground-900 outline-none transition-colors placeholder:text-foreground-400 focus:border-primary-400 focus:ring-1 focus:ring-primary-400"
                />
              </div>

              {/* Anti-spam honeypot */}
              <input
                type="text"
                name="company_alt"
                tabIndex={-1}
                autoComplete="off"
                aria-hidden="true"
                readOnly
                className="demo-hp"
              />

              {status === "error" && (
                <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-600">
                  {errorMsg}
                </p>
              )}

              <button
                type="submit"
                disabled={status === "sending"}
                className="whitespace-nowrap flex w-full items-center justify-center gap-2 rounded-md bg-primary-500 px-6 py-3 text-sm font-semibold text-background-50 transition-colors hover:bg-primary-600 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {status === "sending" ? (
                  <>
                    <i className="ri-loader-4-line animate-spin text-base" />
                    Enviando...
                  </>
                ) : (
                  <>
                    Solicitar demonstração
                    <i className="ri-arrow-right-line" />
                  </>
                )}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}