import { useDemoModal } from "@/pages/landing/components/DemoModal";
import { FundusThumb, OctScan, StatusChip } from "@/pages/landing/components/Mockups";

const OCT_IMG_1 = "https://readdy.ai/api/search-image?query=High-resolution%20optical%20coherence%20tomography%20OCT%20scan%20of%20human%20macula%20and%20retina%20showing%20detailed%20retinal%20layers%2C%20nerve%20fiber%20layer%2C%20ganglion%20cells%2C%20photoreceptors%20and%20foveal%20pit%2C%20clinical%20medical%20imaging%20with%20teal%20and%20cyan%20color%20grading%20on%20dark%20background%2C%20professional%20ophthalmology%20diagnostic%20image%2C%20sharp%20detailed%20medical%20scan%2C%20realistic%20clinical%20photography%2C%20clean%20modern%20interface%20style&width=800&height=600&seq=oct-scan-01&orientation=landscape";
const OCT_IMG_2 = "https://readdy.ai/api/search-image?query=Detailed%20optical%20coherence%20tomography%20OCT%20B-scan%20of%20posterior%20pole%20showing%20retinal%20pigment%20epithelium%2C%20choroid%2C%20sclera%20and%20vitreoretinal%20interface%2C%20clinical%20diagnostic%20imaging%20with%20subtle%20blue-green%20tones%20on%20deep%20charcoal%20background%2C%20high-resolution%20ophthalmic%20medical%20scan%2C%20realistic%20clinical%20photography%2C%20sharp%20anatomical%20detail&width=800&height=600&seq=oct-scan-02&orientation=landscape";
const FUNDUS_IMG_1 = "https://readdy.ai/api/search-image?query=High-resolution%20fundus%20photography%20of%20human%20retina%20showing%20optic%20disc%2C%20macula%2C%20retinal%20blood%20vessels%20and%20orange-red%20background%2C%20clinical%20retinography%20diagnostic%20image%20with%20natural%20warm%20tones%2C%20professional%20ophthalmology%20photograph%2C%20sharp%20detailed%20medical%20imaging%2C%20realistic%20clinical%20photography%2C%20clean%20modern%20style&width=800&height=600&seq=fundus-01&orientation=landscape";

function HeroMockup() {
  return (
    <div className="mx-auto mt-14 w-full max-w-5xl">
      <div className="overflow-hidden rounded-lg border border-background-50/15 bg-background-50 text-left">
        {/* Window bar */}
        <div className="flex items-center justify-between border-b border-background-200 px-4 py-3">
          <div className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-background-300" />
            <span className="h-2.5 w-2.5 rounded-full bg-background-300" />
            <span className="h-2.5 w-2.5 rounded-full bg-background-300" />
          </div>
          <span className="text-xs font-semibold tracking-wide text-foreground-400">
            OCULAR CLINICAL WORKSPACE
          </span>
          <span className="w-12" />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-5">
          {/* Left — patient + exams + analysis */}
          <div className="col-span-2 border-b border-background-200 p-5 lg:border-b-0 lg:border-r">
            <div className="flex items-center gap-3">
              <span className="flex h-11 w-11 items-center justify-center rounded-full bg-primary-100 text-sm font-bold text-primary-700">
                JS
              </span>
              <div>
                <p className="text-sm font-bold text-foreground-950">João da Silva</p>
                <p className="text-xs text-foreground-400">ID PT-000184</p>
              </div>
              <span className="ml-auto text-[11px] text-foreground-400">
                Última atualização
                <br />
                <span className="font-medium text-foreground-600">23 Ago 2026</span>
              </span>
            </div>

            <div className="mt-5">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-foreground-400">
                Exames recentes
              </p>
              <div className="mt-2.5 space-y-2">
                <div className="flex items-center gap-3 rounded-md border border-background-200 p-2.5">
                  <OctScan className="h-10 w-10 shrink-0" src={OCT_IMG_1} />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-foreground-900">OCT Macular</p>
                    <p className="text-[11px] text-foreground-400">23 Ago 2026</p>
                  </div>
                  <StatusChip tone="positive">Analisado</StatusChip>
                </div>
                <div className="flex items-center gap-3 rounded-md border border-background-200 p-2.5">
                  <FundusThumb className="h-10 w-10 shrink-0" src={FUNDUS_IMG_1} />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-foreground-900">Retinografia</p>
                    <p className="text-[11px] text-foreground-400">18 Ago 2026</p>
                  </div>
                  <StatusChip tone="neutral">Disponível</StatusChip>
                </div>
              </div>
            </div>

            <div className="mt-5">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-foreground-400">
                Análise
              </p>
              <div className="mt-2.5 space-y-2">
                <div className="flex items-center gap-2.5 rounded-md bg-primary-50 p-2.5">
                  <span className="flex h-7 w-7 items-center justify-center rounded-md bg-primary-100 text-primary-600">
                    <i className="ri-time-line text-sm" />
                  </span>
                  <div>
                    <p className="text-xs font-semibold text-foreground-900">RetiSync</p>
                    <p className="text-[11px] text-foreground-500">Comparação longitudinal disponível</p>
                  </div>
                </div>
                <div className="flex items-center gap-2.5 rounded-md bg-accent-50 p-2.5">
                  <span className="flex h-7 w-7 items-center justify-center rounded-md bg-accent-100 text-accent-600">
                    <i className="ri-brain-line text-sm" />
                  </span>
                  <div>
                    <p className="text-xs font-semibold text-foreground-900">Ocular AI</p>
                    <p className="text-[11px] text-foreground-500">Análise assistida disponível</p>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Right — longitudinal timeline */}
          <div className="col-span-3 p-5">
            <div className="flex items-center justify-between">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-foreground-400">
                Timeline
              </p>
              <span className="flex items-center gap-1.5 text-[11px] font-medium text-primary-600">
                <i className="ri-history-line text-xs" />
                Histórico longitudinal
              </span>
            </div>

            <div className="mt-10">
              {/* Axis */}
              <div className="relative">
                <div className="absolute inset-x-0 top-5 h-px bg-background-300" />
                <div className="relative grid grid-cols-4">
                  {[
                    { year: "2023", m: "OCT" },
                    { year: "2024", m: "OCT" },
                    { year: "2025", m: "OCT" },
                    { year: "2026", m: "OCT" },
                  ].map((y, i) => (
                    <div key={y.year} className="flex flex-col items-center">
                      <div className="flex flex-col items-center gap-1.5">
                        <span
                          className={`h-3 w-3 rounded-full border-2 ${
                            i === 3 ? "border-primary-500 bg-primary-500" : "border-primary-300 bg-background-50"
                          }`}
                        />
                        <span className="text-xs font-bold text-foreground-900">{y.year}</span>
                        <span className="text-[10px] text-foreground-400">{y.m}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                { y: "2023", kind: "oct" as const, src: OCT_IMG_1 },
                { y: "2024", kind: "fundus" as const, src: FUNDUS_IMG_1 },
                { y: "2025", kind: "oct" as const, src: OCT_IMG_2 },
                { y: "2026", kind: "oct" as const, src: OCT_IMG_1 },
              ].map((t, i) => (
                <div
                  key={t.y}
                  className={`rounded-md border p-1.5 ${i === 3 ? "border-primary-200" : "border-background-200"}`}
                >
                  {t.kind === "oct" ? (
                    <OctScan className="h-16 w-full" label={t.y} src={t.src} />
                  ) : (
                    <FundusThumb className="h-16 w-full" label={t.y} src={t.src} />
                  )}
                </div>
              ))}
            </div>

            <div className="mt-4 flex items-center gap-2 text-[11px] text-foreground-500">
              <i className="ri-information-line" />
              Comparação temporal disponível entre exames de acompanhamento.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function Hero() {
  const { openDemo } = useDemoModal();

  return (
    <section className="relative overflow-hidden bg-primary-950">
      <img
        src="https://readdy.ai/api/search-image?query=Abstract%20artistic%20macro%20of%20a%20human%20retina%20and%20optic%20nerve%20rendered%20as%20flowing%20luminous%20teal%20and%20cyan%20light%20waves%20over%20a%20deep%20dark%20teal%20background%2C%20elegant%20medical%20technology%20aesthetic%2C%20subtle%20glowing%20particles%2C%20cinematic%20depth%20of%20field%2C%20premium%20healthcare%20software%20atmosphere%2C%20high%20detail%20digital%20art&width=1600&height=900&seq=ocular-hero-2026&orientation=landscape"
        alt=""
        aria-hidden="true"
        className="absolute inset-0 h-full w-full object-cover opacity-30"
      />
      <div className="absolute inset-0 bg-gradient-to-b from-primary-950/80 via-primary-950/70 to-primary-950" />

      <div className="relative z-10 mx-auto w-full max-w-6xl px-4 pb-20 pt-32 text-center md:px-6 md:pt-40">
        <span className="inline-flex items-center gap-2 rounded-full border border-background-50/20 bg-background-50/10 px-4 py-1.5 text-xs font-semibold text-background-50 backdrop-blur">
          <span className="h-1.5 w-1.5 rounded-full bg-accent-400" />
          Clinical Core da oftalmologia
        </span>

        <h1 className="mx-auto mt-6 max-w-4xl font-heading text-4xl font-extrabold leading-[1.1] text-background-50 sm:text-5xl md:text-6xl lg:text-[4.25rem]">
          A nova infraestrutura digital da oftalmologia.
        </h1>

        <p className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-background-50/85 md:text-xl">
          Conecte pacientes, exames, imagens, equipamentos, inteligência artificial e gestão em uma
          única plataforma clínica.
        </p>

        <p className="mx-auto mt-3 max-w-xl text-sm text-background-50/60 md:text-base">
          Do exame capturado no equipamento ao acompanhamento longitudinal do paciente.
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
            href="#plataforma"
            className="whitespace-nowrap flex w-full items-center justify-center gap-2 rounded-md border border-background-50/25 bg-background-50/10 px-7 py-3 text-sm font-semibold text-background-50 backdrop-blur hover:bg-background-50/20 sm:w-auto"
          >
            Conhecer a plataforma
          </a>
        </div>

        <HeroMockup />
      </div>
    </section>
  );
}