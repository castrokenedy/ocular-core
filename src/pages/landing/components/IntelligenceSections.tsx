import {
  FundusThumb,
  OctScan,
  Reveal,
  SectionHeading,
  StatusChip,
} from "@/pages/landing/components/Mockups";

const OCT_IMG_1 = "https://readdy.ai/api/search-image?query=High-resolution%20optical%20coherence%20tomography%20OCT%20scan%20of%20human%20macula%20and%20retina%20showing%20detailed%20retinal%20layers%2C%20nerve%20fiber%20layer%2C%20ganglion%20cells%2C%20photoreceptors%20and%20foveal%20pit%2C%20clinical%20medical%20imaging%20with%20teal%20and%20cyan%20color%20grading%20on%20dark%20background%2C%20professional%20ophthalmology%20diagnostic%20image%2C%20sharp%20detailed%20medical%20scan%2C%20realistic%20clinical%20photography%2C%20clean%20modern%20interface%20style&width=800&height=600&seq=oct-scan-01&orientation=landscape";
const OCT_IMG_2 = "https://readdy.ai/api/search-image?query=Detailed%20optical%20coherence%20tomography%20OCT%20B-scan%20of%20posterior%20pole%20showing%20retinal%20pigment%20epithelium%2C%20choroid%2C%20sclera%20and%20vitreoretinal%20interface%2C%20clinical%20diagnostic%20imaging%20with%20subtle%20blue-green%20tones%20on%20deep%20charcoal%20background%2C%20high-resolution%20ophthalmic%20medical%20scan%2C%20realistic%20clinical%20photography%2C%20sharp%20anatomical%20detail&width=800&height=600&seq=oct-scan-02&orientation=landscape";
const FUNDUS_IMG_1 = "https://readdy.ai/api/search-image?query=High-resolution%20fundus%20photography%20of%20human%20retina%20showing%20optic%20disc%2C%20macula%2C%20retinal%20blood%20vessels%20and%20orange-red%20background%2C%20clinical%20retinography%20diagnostic%20image%20with%20natural%20warm%20tones%2C%20professional%20ophthalmology%20photograph%2C%20sharp%20detailed%20medical%20imaging%2C%20realistic%20clinical%20photography%2C%20clean%20modern%20style&width=800&height=600&seq=fundus-01&orientation=landscape";
const FUNDUS_IMG_2 = "https://readdy.ai/api/search-image?query=Professional%20fundus%20autofluorescence%20image%20of%20human%20retina%20displaying%20optic%20nerve%20head%2C%20vascular%20arcades%20and%20macular%20region%2C%20clinical%20diagnostic%20photography%20with%20warm%20amber%20and%20red%20tones%20on%20dark%20background%2C%20detailed%20ophthalmic%20medical%20image%2C%20realistic%20clinical%20photograph%2C%20high%20resolution&width=800&height=600&seq=fundus-02&orientation=landscape";

/* ---------- 7. OCULAR VIEWER ---------- */
const viewerFeatures = [
  "Comparação",
  "Zoom",
  "Anotações",
  "Histórico",
  "Multi-modalidade",
];

export function ViewerSection() {
  return (
    <section className="bg-background-100 py-20 md:py-28">
      <div className="mx-auto max-w-6xl px-4 md:px-6">
        <Reveal>
          <SectionHeading
            eyebrow="Ocular Viewer"
            title="Um visualizador criado para a oftalmologia."
            subtitle="Visualize, compare e acompanhe exames em um ambiente clínico único."
          />
        </Reveal>

        <Reveal delay={120}>
          <div className="mx-auto mt-14 max-w-5xl overflow-hidden rounded-lg border border-background-200 bg-background-50">
            <div className="flex items-center justify-between border-b border-background-200 px-4 py-3">
              <span className="text-xs font-semibold tracking-wide text-foreground-400">OCULAR VIEWER</span>
              <div className="flex items-center gap-2 text-xs text-foreground-500">
                <span className="font-semibold text-foreground-800">João da Silva</span>
                <span className="text-foreground-300">·</span>
                <span>OCT Macular</span>
                <span className="text-foreground-300">·</span>
                <span>23 Ago 2026</span>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-4">
              {/* Main viewport */}
              <div className="col-span-3 p-4">
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-semibold text-foreground-500">OD · Direito</span>
                      <StatusChip tone="positive">Analisado</StatusChip>
                    </div>
                    <OctScan className="h-44 w-full" src={OCT_IMG_1} />
                  </div>
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-semibold text-foreground-500">OS · Esquerdo</span>
                      <StatusChip tone="neutral">Disponível</StatusChip>
                    </div>
                    <OctScan className="h-44 w-full" src={OCT_IMG_2} />
                  </div>
                </div>

                {/* Thumbnail strip */}
                <div className="mt-3 flex gap-2 overflow-x-auto pb-1">
                  {[
                    { side: "OD", src: OCT_IMG_1 },
                    { side: "OS", src: OCT_IMG_2 },
                    { side: "OD", src: OCT_IMG_1 },
                    { side: "OS", src: OCT_IMG_2 },
                  ].map((t, i) => (
                    <OctScan key={i} className="h-14 w-20 shrink-0" label={t.side} src={t.src} />
                  ))}
                </div>

                {/* Toolbar */}
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  {[
                    { icon: "ri-contrast-drop-2-line", label: "Comparação" },
                    { icon: "ri-zoom-in-line", label: "Zoom" },
                    { icon: "ri-edit-line", label: "Anotar" },
                    { icon: "ri-history-line", label: "Histórico" },
                    { icon: "ri-grid-line", label: "Multi-modalidade" },
                  ].map((t) => (
                    <span
                      key={t.label}
                      className="flex cursor-pointer items-center gap-1.5 rounded-md border border-background-200 bg-background-50 px-2.5 py-1.5 text-xs font-medium text-foreground-600 hover:border-primary-200 hover:text-primary-700"
                    >
                      <i className={`${t.icon} text-sm`} />
                      {t.label}
                    </span>
                  ))}
                </div>
              </div>

              {/* Side info panel */}
              <div className="border-t border-background-200 p-4 lg:border-l lg:border-t-0">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-foreground-400">
                  Informações
                </p>
                <dl className="mt-3 space-y-3 text-sm">
                  {[
                    ["Paciente", "João da Silva"],
                    ["Modalidade", "OCT Macular"],
                    ["Equipamento", "Zeiss Cirrus"],
                    ["Data", "23 Ago 2026"],
                    ["Qualidade", "Boa"],
                  ].map(([k, v]) => (
                    <div key={k} className="flex items-start justify-between gap-2">
                      <dt className="text-foreground-400">{k}</dt>
                      <dd className="text-right font-medium text-foreground-800">{v}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            </div>
          </div>
        </Reveal>

        <Reveal delay={160}>
          <div className="mt-6 flex flex-wrap justify-center gap-2">
            {viewerFeatures.map((f) => (
              <span
                key={f}
                className="whitespace-nowrap rounded-full border border-background-200 bg-background-50 px-4 py-1.5 text-sm font-medium text-foreground-600"
              >
                {f}
              </span>
            ))}
          </div>
        </Reveal>
      </div>
    </section>
  );
}

/* ---------- 8. RETISYNC ---------- */
const retisyncSteps = ["Baseline · 2024", "Smart Alignment", "ROI", "Comparação", "Follow-up · 2026"];

export function RetiSyncSection() {
  return (
    <section id="retisync" className="bg-background-50 py-20 md:py-28">
      <div className="mx-auto max-w-6xl px-4 md:px-6">
        <Reveal>
          <SectionHeading
            eyebrow="RetiSync"
            title="Veja o que mudou entre um exame e outro."
            subtitle="Análise longitudinal de imagens retinianas para transformar exames separados em uma visão contínua da evolução."
          />
        </Reveal>

        <Reveal delay={120}>
          <div className="mx-auto mt-14 max-w-4xl rounded-lg border border-background-200 bg-background-100 p-6 md:p-8">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <p className="mb-2 text-xs font-semibold text-foreground-500">Baseline · 2024</p>
                <FundusThumb className="h-40 w-full" src={FUNDUS_IMG_1} />
              </div>
              <div>
                <p className="mb-2 text-xs font-semibold text-foreground-500">Follow-up · 2026</p>
                <FundusThumb className="h-40 w-full" src={FUNDUS_IMG_2} />
              </div>
            </div>

            {/* Flow */}
            <div className="mt-6 flex flex-col items-center gap-2 sm:flex-row sm:items-center sm:justify-between">
              {retisyncSteps.map((s, i) => (
                <div key={s} className="flex flex-1 flex-col items-center gap-2 sm:flex-row">
                  <span
                    className={`whitespace-nowrap rounded-full px-3 py-1.5 text-xs font-semibold ${
                      i === 0 || i === retisyncSteps.length - 1
                        ? "bg-primary-500 text-background-50"
                        : "border border-background-300 bg-background-50 text-foreground-600"
                    }`}
                  >
                    {s}
                  </span>
                  {i < retisyncSteps.length - 1 && (
                    <span className="hidden text-foreground-300 sm:block">
                      <i className="ri-arrow-down-line" />
                    </span>
                  )}
                </div>
              ))}
            </div>

            <div className="mt-8 flex justify-center">
              <a
                href="#recursos"
                className="whitespace-nowrap inline-flex items-center gap-2 rounded-md border border-primary-300 px-6 py-2.5 text-sm font-semibold text-primary-700 hover:bg-primary-50"
              >
                Conhecer o RetiSync
                <i className="ri-arrow-right-line" />
              </a>
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}

/* ---------- 9. OCULAR AI ---------- */
const aiFlow = ["Imagem", "Quality Analysis", "AI Analysis", "Clinical Findings", "Professional Review"];

const aiCards = [
  { icon: "ri-image-line", title: "Análise de imagem", desc: "Processamento estruturado de exames de imagem." },
  { icon: "ri-focus-2-line", title: "Avaliação de qualidade", desc: "Indicadores de qualidade para orientar a análise." },
  { icon: "ri-search-eye-line", title: "Detecção de achados", desc: "Destaque de achados para revisão do profissional." },
  { icon: "ri-user-star-line", title: "Suporte à decisão", desc: "Apoio à avaliação clínica, com decisão final do médico." },
];

export function OcularAISection() {
  return (
    <section id="ocular-ai" className="bg-background-100 py-20 md:py-28">
      <div className="mx-auto max-w-6xl px-4 md:px-6">
        <Reveal>
          <SectionHeading
            eyebrow="Ocular AI"
            title="Inteligência artificial onde ela realmente importa."
            subtitle="Análise automatizada como apoio à avaliação clínica, com revisão e decisão final do profissional."
          />
        </Reveal>

        <Reveal delay={120}>
          <div className="mx-auto mt-14 max-w-4xl rounded-lg border border-background-200 bg-background-50 p-6 md:p-8">
            <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
              <div className="space-y-2.5">
                <OctScan className="h-40 w-full" label="Imagem" src={OCT_IMG_1} />
                <FundusThumb className="h-40 w-full" label="Exame" src={FUNDUS_IMG_1} />
              </div>
              <div className="flex flex-col justify-center space-y-3">
                {aiFlow.map((s, i) => (
                  <div key={s} className="flex items-center gap-3">
                    <span
                      className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                        i === aiFlow.length - 1
                          ? "bg-primary-500 text-background-50"
                          : "bg-background-100 text-foreground-500"
                      }`}
                    >
                      {i + 1}
                    </span>
                    <span className="text-sm font-medium text-foreground-800">{s}</span>
                    {i < aiFlow.length - 1 && (
                      <span className="ml-auto text-foreground-300">
                        <i className="ri-arrow-down-line" />
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <p className="mt-6 rounded-md bg-secondary-50 px-4 py-3 text-sm text-foreground-600">
              <i className="ri-information-line mr-1.5 text-secondary-600" />
              IA como apoio à decisão clínica — a avaliação e a decisão final são sempre do
              profissional.
            </p>
          </div>
        </Reveal>

        <Reveal delay={160}>
          <div className="mx-auto mt-6 grid max-w-4xl grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {aiCards.map((c) => (
              <div key={c.title} className="rounded-lg border border-background-200 bg-background-50 p-5">
                <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-accent-100 text-accent-600">
                  <i className={`${c.icon} text-lg`} />
                </span>
                <h3 className="mt-4 text-sm font-bold text-foreground-950">{c.title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-foreground-500">{c.desc}</p>
              </div>
            ))}
          </div>
        </Reveal>
      </div>
    </section>
  );
}