import PageHeader from "@/components/feature/PageHeader";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";

const integrations = [
  { name: "Ocular ERP", icon: "ri-stack-line", desc: "Sincronização financeira, de cobrança e agendamento", status: "Configurar", tone: "secondary" as const, connected: false },
  { name: "Notificações por E-mail", icon: "ri-mail-send-line", desc: "Alertas automatizados para pacientes e equipe", status: "Conectado", tone: "success" as const, connected: true },
  { name: "DICOM PACS", icon: "ri-database-2-line", desc: "Arquivar e recuperar estudos", status: "Conectado", tone: "success" as const, connected: true },
  { name: "FHIR / HL7", icon: "ri-exchange-line", desc: "Interoperabilidade com sistemas hospitalares", status: "Disponível", tone: "accent" as const, connected: false },
];

export default function Integrations() {
  return (
    <div className="mx-auto max-w-[1200px]">
      <PageHeader
        crumbs={[{ label: "Administração" }, { label: "Integrações" }]}
        title="Integrações"
        subtitle="Conecte o Ocular ao seu ecossistema"
      />

      <div className="space-y-4">
        {integrations.map((it) => (
          <Card key={it.name}>
            <div className="flex items-center gap-4 p-5">
              <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg bg-background-100 text-foreground-700">
                <i className={`${it.icon} text-xl`} />
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="text-base font-semibold text-foreground-950">{it.name}</h3>
                  <Badge tone={it.tone} dot>{it.status}</Badge>
                </div>
                <p className="mt-1 text-sm text-foreground-500">{it.desc}</p>
              </div>
              <button
                className={`whitespace-nowrap rounded-md px-4 py-2 text-sm font-semibold ${
                  it.connected
                    ? "border border-background-200 text-foreground-700 hover:bg-background-100"
                    : "bg-primary-500 text-background-50 hover:bg-primary-600"
                }`}
              >
                {it.connected ? "Gerenciar" : "Conectar"}
              </button>
            </div>
          </Card>
        ))}
      </div>

      <Card className="mt-4">
        <div className="p-5">
          <div className="flex items-center gap-3">
            <span className="flex h-12 w-12 items-center justify-center rounded-lg bg-accent-100 text-accent-700">
              <i className="ri-stack-line text-xl" />
            </span>
            <div>
              <h3 className="text-base font-semibold text-foreground-950">Ocular ERP</h3>
              <p className="text-sm text-foreground-500">
                Sincronize cobranças, agendamentos e dados financeiros com o seu sistema de gestão da clínica.
              </p>
            </div>
          </div>
          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
            {[
              { label: "Sincronização de cobrança", icon: "ri-file-list-3-line" },
              { label: "Sincronização de agendamento", icon: "ri-calendar-check-line" },
              { label: "Relatórios financeiros", icon: "ri-line-chart-line" },
            ].map((f) => (
              <div key={f.label} className="rounded-md bg-background-100 p-3">
                <i className={`${f.icon} text-foreground-500`} />
                <p className="mt-2 text-sm font-medium text-foreground-800">{f.label}</p>
              </div>
            ))}
          </div>
        </div>
      </Card>
    </div>
  );
}