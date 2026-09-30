import {
  FundusThumb,
  OctScan,
  Reveal,
  SectionHeading,
} from "@/pages/landing/components/Mockups";

const OCT_IMG_1 = "https://readdy.ai/api/search-image?query=High-resolution%20optical%20coherence%20tomography%20OCT%20scan%20of%20human%20macula%20and%20retina%20showing%20detailed%20retinal%20layers%2C%20nerve%20fiber%20layer%2C%20ganglion%20cells%2C%20photoreceptors%20and%20foveal%20pit%2C%20clinical%20medical%20imaging%20with%20teal%20and%20cyan%20color%20grading%20on%20dark%20background%2C%20professional%20ophthalmology%20diagnostic%20image%2C%20sharp%20detailed%20medical%20scan%2C%20realistic%20clinical%20photography%2C%20clean%20modern%20interface%20style&width=800&height=600&seq=oct-scan-01&orientation=landscape";
const OCT_IMG_2 = "https://readdy.ai/api/search-image?query=Detailed%20optical%20coherence%20tomography%20OCT%20B-scan%20of%20posterior%20pole%20showing%20retinal%20pigment%20epithelium%2C%20choroid%2C%20sclera%20and%20vitreoretinal%20interface%2C%20clinical%20diagnostic%20imaging%20with%20subtle%20blue-green%20tones%20on%20deep%20charcoal%20background%2C%20high-resolution%20ophthalmic%20medical%20scan%2C%20realistic%20clinical%20photography%2C%20sharp%20anatomical%20detail&width=800&height=600&seq=oct-scan-02&orientation=landscape";

/* ---------- 4. O PROBLEMA ---------- */
const flowSteps = [
  { label: "Equipamentos", icon: "ri-cpu-line" },
  { label: "Exames", icon: "ri-file-list-3-line" },
  { label: "Imagens", icon: "ri-image-2-line" },
  { label: "Paciente", icon: "ri-user-line" },
  { label: "Análise", icon: "ri-line-chart-line" },
  { label: "Laudo", icon: "ri-file-text-line" },
  { label: "Acompanhamento", icon: "ri-time-line" },
];

export function ProblemSection() {
  return (
    <section className="border-b border-background-200 bg-background-50 py-20 md:py-28">
      <div className="mx-auto max-w-6xl px-4 md:px-6">
        <Reveal>
          <SectionHeading
            eyebrow="O desafio"
            title="A imagem oftalmológica não deveria ficar isolada."
            subtitle="Equipamentos, imagens, exames, laudos e histórico clínico frequentemente vivem em sistemas diferentes. O Ocular conecta essas informações em um único fluxo clínico."
          />
        </Reveal>

        <Reveal delay={120}>
          <div className="mt-16 overflow-x-auto pb-2">
            <div className="flex min-w-[860px] items-center justify-between px-2">
              {flowSteps.map((s, i) => (
                <div key={s.label} className="flex flex-1 items-center">
                  <div className="flex flex-col items-center text-center">
                    <span className="flex h-12 w-12 items-center justify-center rounded-lg border border-background-200 bg-background-50 text-foreground-500">
                      <i className={`${s.icon} text-xl`} />
                    </span>
                    <span className="mt-2 whitespace-nowrap text-sm font-semibold text-foreground-800">
                      {s.label}
                    </span>
                  </div>
                  {i < flowSteps.length - 1 && (
                    <div className="relative mx-2 h-px flex-1 bg-background-300">
                      <span className="flow-dot absolute left-1/2 top-1/2 h-2 w-2 -translate-x-1/2 -translate-y-1/2 rounded-full bg-primary-400" />
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}

/* ---------- 5. CLINICAL CORE ---------- */
const coreTabs = [
  "Dados clínicos",
  "Exames",
  "Imagens",
  "Timeline",
  "Laudos",
  "Análises",
  "Documentos",
];

const coreTimeline = [
  { year: "2023", items: ["OCT", "Retinografia"] },
  { year: "2024", items: ["OCT", "Angiografia"] },
  { year: "2025", items: ["OCT", "Retinografia"] },
  { year: "2026", items: ["OCT", "Ocular AI", "RetiSync"] },
];

export function ClinicalCoreSection() {
  return (
    <section id="plataforma" className="bg-background-100 py-20 md:py-28">
      <div className="mx-auto max-w-6xl px-4 md:px-6">
        <Reveal>
          <SectionHeading
            eyebrow="Ocular Clinical Core"
            title="Tudo começa com o paciente."
            subtitle="Uma fonte de verdade clínica para pacientes, exames, imagens e histórico — centrada no paciente, não em menus administrativos."
          />
        </Reveal>

        <Reveal delay={120}>
          <div className="mx-auto mt-14 max-w-5xl overflow-hidden rounded-lg border border-background-200 bg-background-50">
            <div className="flex items-center justify-between border-b border-background-200 px-4 py-3">
              <div className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full bg-background-300" />
                <span className="h-2.5 w-2.5 rounded-full bg-background-300" />
                <span className="h-2.5 w-2.5 rounded-full bg-background-300" />
              </div>
              <span className="text-xs font-semibold tracking-wide text-foreground-400">
                PATIENT WORKSPACE
              </span>
              <span className="w-12" />
            </div>

            <div className="flex flex-col lg:flex-row">
              {/* Side tabs */}
              <div className="flex flex-row flex-wrap gap-1.5 border-b border-background-200 p-4 lg:w-52 lg:flex-col lg:border-b-0 lg:border-r">
                {coreTabs.map((t, i) => (
                  <span
                    key={t}
                    className={`whitespace-nowrap rounded-md px-3 py-2 text-sm font-medium ${
                      i === 0 ? "bg-primary-500 text-background-50" : "text-foreground-500"
                    }`}
                  >
                    {t}
                  </span>
                ))}
              </div>

              {/* Content */}
              <div className="flex-1 p-5 md:p-6">
                <div className="flex items-center gap-3">
                  <span className="flex h-12 w-12 items-center justify-center rounded-full bg-primary-100 text-sm font-bold text-primary-700">
                    JS
                  </span>
                  <div>
                    <p className="text-base font-bold text-foreground-950">João da Silva</p>
                    <p className="text-xs text-foreground-400">PT-000184 · Masculino · 58 anos</p>
                  </div>
                  <span className="ml-auto hidden rounded-full bg-primary-50 px-3 py-1 text-xs font-semibold text-primary-700 sm:block">
                    Paciente
                  </span>
                </div>

                <div className="mt-6">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-foreground-400">
                    Timeline do paciente
                  </p>
                  <div className="mt-4 space-y-5">
                    {coreTimeline.map((row, i) => (
                      <div key={row.year} className="flex items-start gap-4">
                        <span className="w-12 shrink-0 text-sm font-bold text-foreground-900">
                          {row.year}
                        </span>
                        <div className="relative flex-1">
                          {i < coreTimeline.length - 1 && (
                            <span className="absolute -left-4 top-2 h-full w-px bg-background-200" />
                          )}
                          <div className="flex flex-wrap gap-2">
                            {row.items.map((it) => (
                              <span
                                key={it}
                                className="whitespace-nowrap rounded-full border border-background-200 bg-background-50 px-3 py-1 text-xs font-medium text-foreground-600"
                              >
                                {it}
                              </span>
                            ))}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}

/* ---------- 6. TIMELINE LONGITUDINAL ---------- */
const timelineYears = [
  { year: "2023", tag: "Baseline", kind: "oct" },
  { year: "2024", tag: "Follow-up", kind: "fundus" },
  { year: "2025", tag: "Follow-up", kind: "oct" },
  { year: "2026", tag: "Follow-up", kind: "oct" },
];

export function TimelineSection() {
  return (
    <section className="bg-background-50 py-20 md:py-28">
      <div className="mx-auto max-w-6xl px-4 md:px-6">
        <Reveal>
          <SectionHeading
            eyebrow="Patient Timeline"
            title="Não veja apenas o exame. Veja a evolução."
            subtitle="O histórico longitudinal transforma exames isolados em contexto clínico."
          />
        </Reveal>

        <div className="mt-16 grid grid-cols-1 items-center gap-10 lg:grid-cols-2">
          {/* Timeline */}
          <Reveal>
            <div className="space-y-0">
              {timelineYears.map((t, i) => (
                <div key={t.year} className="flex gap-5">
                  <div className="flex flex-col items-center">
                    <span
                      className={`flex h-10 w-10 items-center justify-center rounded-full border-2 ${
                        i === 3
                          ? "border-primary-500 bg-primary-500 text-background-50"
                          : "border-background-300 bg-background-50 text-foreground-400"
                      }`}
                    >
                      {t.kind === "oct" ? (
                        <i className="ri-scan-line text-base" />
                      ) : (
                        <i className="ri-eye-line text-base" />
                      )}
                    </span>
                    {i < timelineYears.length - 1 && (
                      <span className="h-16 w-px bg-background-300" />
                    )}
                  </div>
                  <div className="pb-8">
                    <p className="text-lg font-bold text-foreground-950">{t.year}</p>
                    <div className="mt-1 flex items-center gap-2">
                      <span className="text-sm font-medium text-foreground-600">OCT</span>
                      <span className="rounded-full bg-secondary-100 px-2.5 py-0.5 text-xs font-semibold text-secondary-700">
                        {t.tag}
                      </span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </Reveal>

          {/* Comparison */}
          <Reveal delay={120}>
            <div className="rounded-lg border border-background-200 bg-background-100 p-5">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <p className="mb-2 text-xs font-semibold text-foreground-500">2023 · Baseline</p>
                  <OctScan className="h-40 w-full" src={OCT_IMG_1} />
                </div>
                <div>
                  <p className="mb-2 text-xs font-semibold text-foreground-500">2026 · Follow-up</p>
                  <OctScan className="h-40 w-full" src={OCT_IMG_2} />
                </div>
              </div>

              <div className="mt-5 rounded-md border border-primary-200 bg-primary-50 p-4">
                <div className="flex items-center gap-2">
                  <span className="flex h-8 w-8 items-center justify-center rounded-md bg-primary-100 text-primary-600">
                    <i className="ri-time-line text-base" />
                  </span>
                  <p className="text-sm font-bold text-foreground-950">RetiSync — análise temporal</p>
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  {["Smart Alignment", "ROI Analysis", "Quantitative Change"].map((f) => (
                    <span
                      key={f}
                      className="whitespace-nowrap rounded-full border border-primary-200 bg-background-50 px-3 py-1 text-xs font-medium text-primary-700"
                    >
                      {f}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </Reveal>
        </div>
      </div>
    </section>
  );
}