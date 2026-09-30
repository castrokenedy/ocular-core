import { portalTimeline } from "@/mocks/patientPortal";

const typeMeta = {
  consulta: { icon: "ri-user-heart-line", tone: "text-primary-600", label: "Consulta" },
  exame: { icon: "ri-scan-2-line", tone: "text-accent-600", label: "Exame" },
  laudo: { icon: "ri-file-text-line", tone: "text-secondary-600", label: "Laudo" },
};

export default function PortalHistory() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-heading text-2xl font-bold text-foreground-950">Histórico</h1>
        <p className="mt-1 text-sm text-foreground-500">
          Uma visão simples da sua jornada de acompanhamento, em linguagem acessível.
        </p>
      </div>

      <ol className="relative space-y-6 border-l border-background-200 pl-6">
        {portalTimeline.map((event, i) => {
          const meta = typeMeta[event.type];
          return (
            <li key={i} className="relative">
              <span className="absolute -left-[31px] flex h-6 w-6 items-center justify-center rounded-full border border-background-200 bg-background-50">
                <i className={`${meta.icon} text-sm ${meta.tone}`} />
              </span>
              <div className="rounded-lg border border-background-200 bg-background-50 p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-sm font-semibold text-foreground-900">{event.title}</p>
                  <span className="rounded-full bg-background-100 px-2 py-0.5 text-[11px] font-semibold text-foreground-500">
                    {meta.label}
                  </span>
                </div>
                <p className="mt-0.5 text-xs text-foreground-500">{event.date}</p>
                <p className="mt-2 text-sm leading-relaxed text-foreground-700">{event.description}</p>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}