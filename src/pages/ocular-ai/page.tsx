import PageHeader from "@/components/feature/PageHeader";
import Card, { CardHeader } from "@/components/base/Card";
import Badge from "@/components/base/Badge";

const detections = [
  { name: "Retinopatia diabética", confidence: 94, enabled: true },
  { name: "Degeneração macular relacionada à idade", confidence: 91, enabled: true },
  { name: "Glaucoma (CFNR)", confidence: 88, enabled: true },
  { name: "Retinopatia hipertensiva", confidence: 82, enabled: true },
  { name: "Oclusão de veia retiniana", confidence: 86, enabled: false },
];

const analyses = [
  { patient: "Maria Oliveira", exam: "OCT Mácula", result: "Sem mudança significativa", confidence: 96, time: "há 12 min" },
  { patient: "João Silva", exam: "Campo Visual", result: "Escotoma arqueado superior", confidence: 89, time: "há 1 h" },
  { patient: "Carlos Ferreira", exam: "Angiografia", result: "Vazamento leve — mácula", confidence: 92, time: "há 2 h" },
  { patient: "Beatriz Lima", exam: "OCT CFNR", result: "Afinamento limítrofe", confidence: 84, time: "há 3 h" },
];

export default function OcularAI() {
  return (
    <div className="mx-auto max-w-[1200px]">
      <PageHeader
        crumbs={[{ label: "Imagem" }, { label: "Ocular AI" }]}
        title="Ocular AI"
        subtitle="Detecção e análise assistidas por IA"
        actions={
          <button className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600">
            <i className="ri-brain-line mr-1.5" /> Executar Análise de IA
          </button>
        }
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Modelos de Detecção" subtitle="Configure as patologias ativas" />
          <ul className="divide-y divide-background-100">
            {detections.map((d) => (
              <li key={d.name} className="flex items-center gap-3 px-5 py-3">
                <span className="flex h-8 w-8 items-center justify-center rounded-md bg-accent-100 text-accent-700">
                  <i className="ri-brain-line" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium text-foreground-900">{d.name}</p>
                  <p className="text-xs text-foreground-500">Limiar de confiança {d.confidence}%</p>
                </div>
                <button
                  type="button"
                  className={`relative h-5 w-9 rounded-full transition-colors ${
                    d.enabled ? "bg-primary-500" : "bg-background-300"
                  }`}
                >
                  <span
                    className={`absolute top-0.5 h-4 w-4 rounded-full bg-background-50 transition-transform ${
                      d.enabled ? "translate-x-4" : "translate-x-0.5"
                    }`}
                  />
                </button>
              </li>
            ))}
          </ul>
        </Card>

        <Card>
          <CardHeader title="Análises Recentes" subtitle="Últimos resultados de IA" />
          <ul className="divide-y divide-background-100">
            {analyses.map((a) => (
              <li key={a.patient} className="px-5 py-3">
                <div className="flex items-center justify-between">
                  <p className="text-sm font-medium text-foreground-900">{a.patient}</p>
                  <Badge tone="accent">{a.confidence}%</Badge>
                </div>
                <p className="mt-0.5 text-xs text-foreground-500">
                  {a.exam} · {a.result}
                </p>
                <p className="mt-0.5 text-[11px] text-foreground-400">{a.time}</p>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <p className="mt-4 flex items-start gap-2 rounded-lg border border-accent-200 bg-accent-50/60 px-4 py-3 text-xs text-accent-900">
        <i className="ri-information-line mt-0.5 shrink-0" />
        <span>Os resultados de IA são informações de suporte à decisão e exigem revisão médica.</span>
      </p>
    </div>
  );
}