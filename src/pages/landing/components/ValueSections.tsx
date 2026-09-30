import { useDemoModal } from "@/pages/landing/components/DemoModal";
import { OctScan, Reveal, SectionHeading } from "@/pages/landing/components/Mockups";

/* ---------- 14. CAPACIDADE (substitui números) ---------- */
const capabilities = [
  { n: "01", title: "Multi-clínica", desc: "Estrutura pronta para múltiplas unidades e equipes." },
  { n: "02", title: "Multi-equipamento", desc: "Conecta diferentes modalidades de imagem." },
  { n: "03", title: "DICOM Ready", desc: "Arquitetura preparada para o padrão de imagem." },
  { n: "04", title: "API First", desc: "Integrações por interfaces abertas e seguras." },
];

export function CapacitySection() {
  return (
    <section className="border-y border-background-200 bg-background-50">
      <div className="mx-auto max-w-6xl px-4 py-16 md:px-6 md:py-20">
        <Reveal>
          <SectionHeading eyebrow="Arquitetura" title="Construído para escalar com sua clínica." />
        </Reveal>
        <Reveal delay={120}>
          <div className="mt-12 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {capabilities.map((c) => (
              <div key={c.n} className="rounded-lg border border-background-200 bg-background-50 p-6">
                <span className="font-heading text-3xl font-extrabold text-primary-200">{c.n}</span>
                <h3 className="mt-3 font-heading text-base font-bold text-foreground-950">{c.title}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-foreground-500">{c.desc}</p>
              </div>
            ))}
          </div>
        </Reveal>
      </div>
    </section>
  );
}

/* ---------- 15. RECURSOS ---------- */
const features = [
  { icon: "ri-database-2-line", title: "Clinical Core", desc: "Pacientes, exames, imagens e histórico em uma única fonte de verdade." },
  { icon: "ri-eye-line", title: "Clinical Viewer", desc: "Visualização avançada e comparação de imagens." },
  { icon: "ri-time-line", title: "Patient Timeline", desc: "Acompanhamento longitudinal de exames." },
  { icon: "ri-line-chart-line", title: "RetiSync", desc: "Análise temporal e comparação inteligente." },
  { icon: "ri-brain-line", title: "Ocular AI", desc: "Inteligência artificial como apoio à análise clínica." },
  { icon: "ri-cpu-line", title: "Device Integration", desc: "Arquitetura preparada para integração com equipamentos." },
  { icon: "ri-file-text-line", title: "Smart Reports", desc: "Templates e fluxo de laudos." },
  { icon: "ri-building-2-line", title: "Ocular ERP", desc: "Integração entre operação clínica e gestão." },
];

export function FeaturesSection() {
  return (
    <section id="recursos" className="bg-background-100 py-20 md:py-28">
      <div className="mx-auto max-w-6xl px-4 md:px-6">
        <Reveal>
          <SectionHeading
            eyebrow="Recursos"
            title="Uma experiência clínica integrada."
            subtitle="Cada capacidade resolve uma parte da jornada — juntas, formam uma plataforma clínica única."
          />
        </Reveal>

        <Reveal delay={120}>
          <div className="mt-14 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {features.map((f) => (
              <div
                key={f.title}
                className="group rounded-lg border border-background-200 bg-background-50 p-6 transition-all duration-200 hover:-translate-y-0.5 hover:border-primary-200"
              >
                <span className="flex h-11 w-11 items-center justify-center rounded-lg bg-primary-100 text-primary-600">
                  <i className={`${f.icon} text-xl`} />
                </span>
                <h3 className="mt-5 font-heading text-base font-bold text-foreground-950">{f.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-foreground-500">{f.desc}</p>
              </div>
            ))}
          </div>
        </Reveal>
      </div>
    </section>
  );
}

/* ---------- 16. PRINCÍPIOS (substitui depoimentos) ---------- */
const principles = [
  { icon: "ri-stethoscope-line", title: "Experiência clínica" },
  { icon: "ri-tools-line", title: "Engenharia" },
  { icon: "ri-brain-line", title: "Inteligência artificial" },
  { icon: "ri-git-merge-line", title: "Interoperabilidade" },
];

export function PrinciplesSection() {
  return (
    <section className="bg-background-50 py-20 md:py-28">
      <div className="mx-auto max-w-6xl px-4 md:px-6">
        <Reveal>
          <SectionHeading
            eyebrow="Princípios"
            title="Construído para a próxima geração da oftalmologia."
            subtitle="Uma plataforma clínica que une o domínio médico à engenharia de software."
          />
        </Reveal>

        <Reveal delay={120}>
          <div className="mt-14 flex flex-col items-center justify-center gap-4 sm:flex-row sm:flex-wrap">
            {principles.map((p, i) => (
              <div key={p.title} className="flex items-center gap-4 sm:gap-6">
                <div className="flex flex-col items-center gap-2 rounded-lg border border-background-200 bg-background-100 px-6 py-5 text-center">
                  <span className="flex h-11 w-11 items-center justify-center rounded-lg bg-accent-100 text-accent-600">
                    <i className={`${p.icon} text-xl`} />
                  </span>
                  <span className="whitespace-nowrap text-sm font-semibold text-foreground-800">
                    {p.title}
                  </span>
                </div>
                {i < principles.length - 1 && (
                  <span className="hidden font-heading text-2xl text-foreground-300 sm:block">+</span>
                )}
              </div>
            ))}
          </div>
        </Reveal>
      </div>
    </section>
  );
}

/* ---------- 17. CTA FINAL ---------- */
export function FinalCta() {
  const { openDemo } = useDemoModal();
  return (
    <section className="relative overflow-hidden bg-primary-950">
      <div className="absolute inset-0 opacity-10">
        <div className="mx-auto grid h-full max-w-5xl grid-cols-3 gap-4 p-8">
          {Array.from({ length: 9 }).map((_, i) => (
            <OctScan key={i} className="h-full min-h-[60px] w-full" />
          ))}
        </div>
      </div>
      <div className="absolute inset-0 bg-gradient-to-b from-primary-950/40 to-primary-950/90" />

      <div className="relative z-10 mx-auto max-w-4xl px-4 py-24 text-center md:px-6 md:py-32">
        <h2 className="mx-auto max-w-3xl font-heading text-3xl font-bold leading-tight text-background-50 md:text-4xl lg:text-5xl">
          A próxima geração da oftalmologia começa aqui.
        </h2>
        <p className="mx-auto mt-5 max-w-xl text-base text-background-50/75 md:text-lg">
          Conecte imagem, inteligência e gestão em uma única plataforma clínica.
        </p>
        <div className="mt-9 flex flex-col items-center justify-center gap-3 sm:flex-row">
          <button
            type="button"
            onClick={openDemo}
            className="whitespace-nowrap flex w-full items-center justify-center gap-2 rounded-md bg-primary-500 px-7 py-3 text-sm font-semibold text-background-50 hover:bg-primary-600 sm:w-auto"
          >
            Solicitar demonstração
            <i className="ri-arrow-right-line" />
          </button>
          <a
            href="#ecossistema"
            className="whitespace-nowrap flex w-full items-center justify-center gap-2 rounded-md border border-background-50/25 bg-background-50/10 px-7 py-3 text-sm font-semibold text-background-50 backdrop-blur hover:bg-background-50/20 sm:w-auto"
          >
            Conhecer o ecossistema
          </a>
        </div>
      </div>
    </section>
  );
}