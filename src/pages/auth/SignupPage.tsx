import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AuthShell from "@/pages/auth/components/AuthShell";
import { supabase } from "@/lib/supabase";
import { ensureProfile, translateAuthError } from "@/lib/auth";

type Role = "medico" | "clinica";

export default function SignupPage() {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<Role>("medico");
  const [crm, setCrm] = useState("");
  const [clinic, setClinic] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    setLoading(true);

    const meta = {
      full_name: fullName,
      role,
      crm: role === "medico" ? crm : null,
      clinic: role === "clinica" ? clinic : null,
    };

    const { data, error: err } = await supabase.auth.signUp({
      email,
      password,
      options: { data: meta },
    });

    if (err) {
      setError(translateAuthError(err.message));
      setLoading(false);
      return;
    }

    if (data.session && data.user) {
      await ensureProfile(data.user);
      setLoading(false);
      navigate("/dashboard", { replace: true });
      return;
    }

    setLoading(false);
    setInfo("Conta criada! Verifique seu e-mail para confirmar antes de entrar.");
  };

  return (
    <AuthShell
      title="Crie sua conta"
      subtitle="Comece a organizar exames, laudos e imagens da sua clínica."
      footer={
        <p className="text-center text-sm text-foreground-500">
          Já tem uma conta?{" "}
          <Link to="/login" className="font-semibold text-primary-600 hover:text-primary-700">
            Entrar
          </Link>
        </p>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {/* Role selector */}
        <div>
          <label className="mb-1.5 block text-sm font-medium text-foreground-800">
            Tipo de conta
          </label>
          <div className="flex gap-2 rounded-full border border-background-200 bg-background-50 p-1">
            {([
              { value: "medico" as const, label: "Médico(a)" },
              { value: "clinica" as const, label: "Clínica / Instituição" },
            ]).map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => setRole(opt.value)}
                className={`whitespace-nowrap flex-1 rounded-full px-3 py-1.5 text-sm font-medium transition-colors ${
                  role === opt.value
                    ? "bg-primary-500 text-background-50"
                    : "text-foreground-600 hover:bg-background-100"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label htmlFor="fullName" className="mb-1.5 block text-sm font-medium text-foreground-800">
            {role === "medico" ? "Nome completo" : "Nome da clínica"}
          </label>
          <input
            id="fullName"
            name="full_name"
            type="text"
            required
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2.5 text-sm text-foreground-900 placeholder:text-foreground-400 focus:border-primary-400 focus:outline-none focus:ring-2 focus:ring-primary-100"
            placeholder={role === "medico" ? "Dra. Ana Souza" : "Retina Institute"}
          />
        </div>

        {role === "medico" && (
          <div>
            <label htmlFor="crm" className="mb-1.5 block text-sm font-medium text-foreground-800">
              CRM (opcional)
            </label>
            <input
              id="crm"
              name="crm"
              type="text"
              value={crm}
              onChange={(e) => setCrm(e.target.value)}
              className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2.5 text-sm text-foreground-900 placeholder:text-foreground-400 focus:border-primary-400 focus:outline-none focus:ring-2 focus:ring-primary-100"
              placeholder="CRM-SP 123456"
            />
          </div>
        )}

        <div>
          <label htmlFor="email" className="mb-1.5 block text-sm font-medium text-foreground-800">
            E-mail
          </label>
          <input
            id="email"
            name="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2.5 text-sm text-foreground-900 placeholder:text-foreground-400 focus:border-primary-400 focus:outline-none focus:ring-2 focus:ring-primary-100"
            placeholder="voce@clinica.com"
          />
        </div>

        <div>
          <label htmlFor="password" className="mb-1.5 block text-sm font-medium text-foreground-800">
            Senha
          </label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="new-password"
            required
            minLength={6}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2.5 text-sm text-foreground-900 placeholder:text-foreground-400 focus:border-primary-400 focus:outline-none focus:ring-2 focus:ring-primary-100"
            placeholder="Mínimo de 6 caracteres"
          />
        </div>

        {error && (
          <div className="flex items-start gap-2 rounded-md bg-red-50 px-3 py-2.5 text-sm text-red-700">
            <i className="ri-error-warning-line mt-0.5" />
            {error}
          </div>
        )}

        {info && (
          <div className="flex items-start gap-2 rounded-md bg-primary-50 px-3 py-2.5 text-sm text-primary-700">
            <i className="ri-mail-check-line mt-0.5" />
            {info}
          </div>
        )}

        <button
          type="submit"
          disabled={loading}
          className="whitespace-nowrap flex w-full items-center justify-center gap-2 rounded-md bg-primary-500 px-4 py-2.5 text-sm font-semibold text-background-50 hover:bg-primary-600 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {loading && (
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-background-50/40 border-t-background-50" />
          )}
          {loading ? "Criando conta…" : "Criar conta"}
        </button>
      </form>
    </AuthShell>
  );
}