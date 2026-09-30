import { Link } from "react-router-dom";

// Atalhos do prontuário. Sem métricas fictícias — são apenas pontos de navegação
// para os módulos externos (RetiSync / Ocular AI).
export default function QuickAccess() {
  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
      {/* RetiSync */}
      <Link
        to="/retisync"
        className="group relative overflow-hidden rounded-xl border border-background-200 bg-background-50 p-5 transition-colors hover:border-primary-300"
      >
        <div className="flex items-start justify-between">
          <span className="flex h-11 w-11 items-center justify-center rounded-lg bg-primary-100 text-primary-700">
            <i className="ri-time-line text-xl" />
          </span>
          <span className="rounded-full bg-background-100 px-2.5 py-1 text-[11px] font-semibold text-foreground-500">
            Módulo
          </span>
        </div>
        <h3 className="mt-4 text-sm font-semibold text-foreground-950">Análise Temporal RetiSync</h3>
        <p className="mt-1 text-xs leading-relaxed text-foreground-500">
          Compare imagens baseline vs. follow-up com alinhamento inteligente e detecção quantitativa de mudanças.
        </p>
        <div className="mt-3 flex items-center justify-end">
          <span className="flex items-center gap-1 text-xs font-semibold text-primary-600 transition-colors group-hover:text-primary-700">
            Abrir <i className="ri-arrow-right-line" />
          </span>
        </div>
      </Link>

      {/* Ocular AI */}
      <Link
        to="/ocular-ai"
        className="group relative overflow-hidden rounded-xl border border-background-200 bg-background-50 p-5 transition-colors hover:border-accent-300"
      >
        <div className="flex items-start justify-between">
          <span className="flex h-11 w-11 items-center justify-center rounded-lg bg-accent-100 text-accent-700">
            <i className="ri-brain-line text-xl" />
          </span>
          <span className="rounded-full bg-background-100 px-2.5 py-1 text-[11px] font-semibold text-foreground-500">
            Módulo
          </span>
        </div>
        <h3 className="mt-4 text-sm font-semibold text-foreground-950">Análise Ocular AI</h3>
        <p className="mt-1 text-xs leading-relaxed text-foreground-500">
          Detecção assistida por IA e suporte à decisão nos estudos de imagem do seu paciente.
        </p>
        <div className="mt-3 flex items-center justify-end">
          <span className="flex items-center gap-1 text-xs font-semibold text-accent-600 transition-colors group-hover:text-accent-700">
            Abrir <i className="ri-arrow-right-line" />
          </span>
        </div>
      </Link>
    </div>
  );
}