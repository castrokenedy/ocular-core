import { Reveal, SectionHeading } from "@/pages/landing/components/Mockups";

/* ---------- 10. DEVICE INTEGRATION ---------- */
const deviceBadges = ["DICOM Ready", "API First", "Multi-device", "Cloud Ready"];

export function DeviceSection() {
  return (
    <section id="integracoes" className="bg-background-50 py-20 md:py-28">
      <div className="mx-auto max-w-6xl px-4 md:px-6">
        <Reveal>
          <SectionHeading
            eyebrow="Device Integration"
            title="Do equipamento ao diagnóstico."
            subtitle="O Ocular foi pensado para conectar a infraestrutura de imagem que sua clínica já utiliza."
          />
        </Reveal>

        <Reveal delay={120}>
          <div className="mx-auto mt-14 max-w-4xl">
            {/* Devices row */}
            <div className="flex flex-wrap justify-center gap-3">
              {["ZEISS", "TOPCON", "HEIDELBERG", "NIDEK", "OUTROS EQUIPAMENTOS"].map((d) => (
                <span
                  key={d}
                  className="whitespace-nowrap rounded-lg border border-background-200 bg-background-100 px-4 py-2 text-sm font-semibold text-foreground-700"
                >
                  {d}
                </span>
              ))}
            </div>

            {/* Connectors */}
            <div className="mt-5 flex justify-center">
              <span className="flow-dot mt-2 h-2 w-2 rounded-full bg-primary-400" />
            </div>
            <div className="mt-2 flex flex-wrap justify-center gap-3">
              {["DICOM", "DICOMweb", "Ocular Connector"].map((c) => (
                <span
                  key={c}
                  className="whitespace-nowrap rounded-full border border-primary-200 bg-primary-50 px-4 py-1.5 text-xs font-semibold text-primary-700"
                >
                  {c}
                </span>
              ))}
            </div>

            <div className="mt-5 flex justify-center">
              <span className="flex h-8 w-px bg-background-300" />
            </div>

            {/* Gateway / Core */}
            <div className="flex flex-col items-center gap-4 sm:flex-row sm:justify-center">
              <div className="rounded-lg border border-background-200 bg-background-100 px-5 py-3 text-center">
                <p className="text-sm font-bold text-foreground-900">Ocular Gateway</p>
                <p className="text-xs text-foreground-400">Camada de integração</p>
              </div>
              <span className="hidden text-foreground-300 sm:block">
                <i className="ri-arrow-right-line" />
              </span>
              <div className="rounded-lg border-2 border-primary-300 bg-primary-50 px-6 py-3 text-center">
                <p className="text-sm font-bold text-primary-800">Ocular Core</p>
                <p className="text-xs text-primary-600">Fonte central do domínio clínico</p>
              </div>
            </div>

            <div className="mt-4 flex justify-center">
              <span className="flex h-8 w-px bg-background-300" />
            </div>

            {/* Outputs */}
            <div className="flex flex-wrap justify-center gap-3">
              {["Viewer", "RetiSync", "Ocular AI", "Laudos"].map((o) => (
                <span
                  key={o}
                  className="whitespace-nowrap rounded-md border border-background-200 bg-background-50 px-4 py-2 text-sm font-medium text-foreground-600"
                >
                  {o}
                </span>
              ))}
            </div>

            <p className="mx-auto mt-8 max-w-2xl text-center text-sm text-foreground-500">
              Arquitetura preparada para integração — conecte a infraestrutura de imagem que sua
              clínica já utiliza.
            </p>

            <div className="mt-6 flex flex-wrap justify-center gap-2">
              {deviceBadges.map((b) => (
                <span
                  key={b}
                  className="whitespace-nowrap inline-flex items-center gap-1.5 rounded-full border border-secondary-200 bg-secondary-50 px-3.5 py-1.5 text-xs font-semibold text-secondary-700"
                >
                  <i className="ri-checkbox-circle-line text-sm" />
                  {b}
                </span>
              ))}
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}

/* ---------- 11. WORKFLOW ---------- */
const workflow = [
  { n: "01", title: "Conecte", desc: "Equipamentos e sistemas.", icon: "ri-plug-line" },
  { n: "02", title: "Centralize", desc: "Pacientes, exames e imagens.", icon: "ri-database-2-line" },
  { n: "03", title: "Analise", desc: "Viewer, RetiSync e Ocular AI.", icon: "ri-line-chart-line" },
  { n: "04", title: "Gerencie", desc: "Laudos, operação e integração com ERP.", icon: "ri-building-2-line" },
];

export function WorkflowSection() {
  return (
    <section id="como-funciona" className="bg-background-100 py-20 md:py-28">
      <div className="mx-auto max-w-6xl px-4 md:px-6">
        <Reveal>
          <SectionHeading eyebrow="Workflow" title="Um fluxo clínico, do início ao fim." />
        </Reveal>

        <Reveal delay={120}>
          <div className="relative mt-14">
            <div className="absolute left-0 right-0 top-7 hidden h-px bg-background-300 lg:block" />
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {workflow.map((w) => (
                <div key={w.n} className="relative rounded-lg border border-background-200 bg-background-50 p-6">
                  <span className="flex h-14 w-14 items-center justify-center rounded-lg bg-primary-100 text-primary-600">
                    <i className={`${w.icon} text-2xl`} />
                  </span>
                  <span className="absolute right-5 top-4 font-heading text-3xl font-extrabold text-background-200">
                    {w.n}
                  </span>
                  <h3 className="mt-5 font-heading text-lg font-bold text-foreground-950">{w.title}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-foreground-500">{w.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}

/* ---------- 12. OCULAR ERP ---------- */
const erpFlow = ["Exame realizado", "Laudo finalizado", "Evento clínico", "Ocular ERP", "Gestão"];
const erpAreas = ["Financeiro", "Estoque", "Equipamentos", "Manutenção", "Operação"];

export function ErpSection() {
  return (
    <section className="bg-background-50 py-20 md:py-28">
      <div className="mx-auto max-w-6xl px-4 md:px-6">
        <Reveal>
          <SectionHeading
            eyebrow="Ocular ERP"
            title="Da operação clínica à gestão."
            subtitle="O Ocular conecta o fluxo clínico ao sistema administrativo da clínica."
          />
        </Reveal>

        <Reveal delay={120}>
          <div className="mx-auto mt-14 max-w-4xl rounded-lg border border-background-200 bg-background-100 p-6 md:p-8">
            <div className="flex flex-col items-center gap-3 sm:flex-row sm:justify-between">
              {erpFlow.map((s, i) => (
                <div key={s} className="flex flex-1 flex-col items-center gap-3 sm:flex-row">
                  <span
                    className={`whitespace-nowrap rounded-lg px-4 py-2.5 text-center text-sm font-semibold ${
                      s === "Ocular ERP"
                        ? "bg-primary-500 text-background-50"
                        : "border border-background-300 bg-background-50 text-foreground-700"
                    }`}
                  >
                    {s}
                  </span>
                  {i < erpFlow.length - 1 && (
                    <span className="text-foreground-300">
                      <i className="ri-arrow-down-line sm:hidden" />
                      <i className="ri-arrow-right-line hidden sm:block" />
                    </span>
                  )}
                </div>
              ))}
            </div>

            <div className="mt-8 flex flex-wrap justify-center gap-2">
              {erpAreas.map((a) => (
                <span
                  key={a}
                  className="whitespace-nowrap rounded-full border border-secondary-200 bg-secondary-50 px-4 py-1.5 text-sm font-medium text-secondary-700"
                >
                  {a}
                </span>
              ))}
            </div>

            <p className="mx-auto mt-6 max-w-2xl text-center text-sm text-foreground-500">
              O Ocular Clinical Core é responsável pelo domínio clínico. O Ocular ERP cuida do
              domínio administrativo e operacional.
            </p>
          </div>
        </Reveal>
      </div>
    </section>
  );
}

/* ---------- 13. ECOSSISTEMA ---------- */
export function EcosystemSection() {
  return (
    <section id="ecossistema" className="bg-background-100 py-20 md:py-28">
      <div className="mx-auto max-w-6xl px-4 md:px-6">
        <Reveal>
          <SectionHeading
            eyebrow="Ocular Ecosystem"
            title="Uma plataforma. Várias inteligências."
            subtitle="O Ocular foi projetado como um ecossistema modular, onde cada componente resolve uma parte específica da jornada clínica."
          />
        </Reveal>

        <Reveal delay={120}>
          <div className="mx-auto mt-14 max-w-4xl">
            <div className="flex flex-col items-center">
              <div className="rounded-lg border-2 border-primary-300 bg-primary-50 px-8 py-3 text-center">
                <p className="font-heading text-lg font-bold text-primary-800">OCULAR</p>
                <p className="text-xs text-primary-600">Clinical Core</p>
              </div>

              <span className="my-2 flex h-8 w-px bg-background-300" />

              <div className="grid w-full grid-cols-1 gap-4 sm:grid-cols-3">
                {[
                  { name: "RetiSync", tag: "Inteligência temporal", icon: "ri-time-line" },
                  { name: "Ocular AI", tag: "Inteligência computacional", icon: "ri-brain-line" },
                  { name: "Ocular ERP", tag: "Gestão administrativa", icon: "ri-building-2-line" },
                ].map((m) => (
                  <div
                    key={m.name}
                    className="rounded-lg border border-background-200 bg-background-50 p-5 text-center"
                  >
                    <span className="mx-auto flex h-11 w-11 items-center justify-center rounded-lg bg-background-100 text-foreground-600">
                      <i className={`${m.icon} text-xl`} />
                    </span>
                    <p className="mt-3 font-heading text-base font-bold text-foreground-950">{m.name}</p>
                    <p className="mt-1 text-xs text-foreground-500">{m.tag}</p>
                  </div>
                ))}
              </div>

              <span className="my-2 flex h-8 w-px bg-background-300" />

              <div className="rounded-full border border-background-200 bg-background-50 px-6 py-2 text-sm font-semibold text-foreground-700">
                Patient Journey
              </div>
            </div>

            {/* Upcoming */}
            <div className="mx-auto mt-10 max-w-3xl border-t border-dashed border-background-300 pt-6">
              <p className="text-center text-xs font-semibold uppercase tracking-widest text-foreground-400">
                Próximas capacidades do ecossistema
              </p>
              <div className="mt-4 flex flex-wrap justify-center gap-3">
                {["Ocular Patient", "Expert Network", "Equipment Marketplace"].map((u) => (
                  <span
                    key={u}
                    className="whitespace-nowrap rounded-full border border-background-200 bg-background-50 px-4 py-1.5 text-sm font-medium text-foreground-400"
                  >
                    {u}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}