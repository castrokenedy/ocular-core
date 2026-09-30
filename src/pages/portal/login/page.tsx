import { useState } from "react";
import { useNavigate } from "react-router-dom";

export default function PortalLogin() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!email.trim() || !password.trim()) {
      setError("Informe seu e-mail e senha para continuar.");
      return;
    }
    navigate("/portal/home");
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-background-100 px-4">
      <div className="grid w-full max-w-4xl overflow-hidden rounded-2xl border border-background-200 bg-background-50 lg:grid-cols-2">
        {/* Painel de boas-vindas */}
        <div className="hidden flex-col justify-between bg-gradient-to-br from-primary-600 to-accent-600 p-10 text-background-50 lg:flex">
          <div className="flex items-center gap-2.5">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-background-50/20">
              <i className="ri-eye-line text-xl" />
            </span>
            <span className="font-heading text-lg font-bold tracking-tight">OCULAR</span>
          </div>
          <div>
            <h1 className="font-heading text-3xl font-bold leading-tight">
              Seus exames e laudos,<br />de um jeito simples.
            </h1>
            <p className="mt-4 text-sm leading-relaxed text-background-50/90">
              Acompanhe seus exames oftalmológicos, acesse seus laudos e compartilhe suas informações com segurança.
            </p>
          </div>
          <div className="space-y-2 text-sm text-background-50/80">
            <p className="flex items-center gap-2"><i className="ri-shield-check-line" /> Dados protegidos</p>
            <p className="flex items-center gap-2"><i className="ri-time-line" /> Acesso a qualquer momento</p>
          </div>
        </div>

        {/* Formulário de login */}
        <div className="p-8 md:p-10">
          <div className="mb-6 flex items-center gap-2.5 lg:hidden">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-primary-500 to-accent-500 text-background-50">
              <i className="ri-eye-line text-lg" />
            </span>
            <span className="font-heading text-lg font-bold text-foreground-950">OCULAR</span>
          </div>

          <h2 className="font-heading text-xl font-bold text-foreground-950">Bem-vindo(a) de volta</h2>
          <p className="mt-1 text-sm text-foreground-500">Entre para acessar seu portal pessoal.</p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label className="mb-1 block text-sm font-semibold text-foreground-700">E-mail</label>
              <input
                type="email"
                name="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="seu@email.com"
                className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2.5 text-sm text-foreground-900 placeholder:text-foreground-400 focus:border-primary-400 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-semibold text-foreground-700">Senha</label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2.5 text-sm text-foreground-900 placeholder:text-foreground-400 focus:border-primary-400 focus:outline-none"
              />
            </div>

            {error && (
              <p className="rounded-md bg-rose-50 px-3 py-2 text-sm text-rose-700">
                <i className="ri-error-warning-line mr-1" /> {error}
              </p>
            )}

            <button
              type="submit"
              className="w-full whitespace-nowrap rounded-md bg-primary-500 px-4 py-2.5 text-sm font-semibold text-background-50 hover:bg-primary-600"
            >
              Entrar
            </button>
          </form>

          <p className="mt-6 text-center text-xs text-foreground-400">
            Esqueceu a senha? Entre em contato com a sua clínica.
          </p>
        </div>
      </div>
    </div>
  );
}