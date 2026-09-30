import PageHeader from "@/components/feature/PageHeader";
import Card from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { useAsyncData } from "@/hooks/useAsyncData";
import { listDevices } from "@/services/devices.service";
import { DEVICE_INTEGRATION_LABELS, DEVICE_MONITORING_LABEL, deviceIntegrationLabel } from "@/lib/imagingStatus";
import type { Device } from "@/types/clinical";

const integrationIcon: Record<string, string> = {
  dicom: "ri-database-2-line",
  dicomweb: "ri-cloud-line",
  connector: "ri-plug-line",
  folder: "ri-folder-open-line",
  manual: "ri-upload-cloud-2-line",
  api: "ri-code-s-slash-line",
};

export default function DeviceIntegration() {
  const { data, loading, error, reload } = useAsyncData<Device[]>(() => listDevices(), []);
  const devices = data ?? [];

  const keys = Object.keys(DEVICE_INTEGRATION_LABELS);
  const rows = keys.map((key) => ({
    key,
    label: DEVICE_INTEGRATION_LABELS[key],
    icon: integrationIcon[key] ?? "ri-plug-line",
    devices: devices.filter((d) => (d.integration_type ?? d.integration) === key),
  }));

  return (
    <div className="mx-auto max-w-[1200px]">
      <PageHeader
        crumbs={[{ label: "Imagem" }, { label: "Equipamentos", to: "/devices" }, { label: "Central de Integração" }]}
        title="Central de Integração de Equipamentos"
        subtitle="Como os equipamentos de imagem se conectam ao Ocular"
        actions={
          <button
            type="button"
            onClick={reload}
            className="whitespace-nowrap rounded-md border border-background-200 bg-background-50 px-4 py-2 text-sm font-medium text-foreground-700 hover:bg-background-100"
          >
            <i className="ri-refresh-line mr-1.5" /> Atualizar
          </button>
        }
      />

      <div className="mb-5 flex items-start gap-3 rounded-lg border border-accent-200 bg-accent-50/60 px-4 py-3">
        <i className="ri-information-line mt-0.5 text-lg text-accent-700" />
        <p className="text-sm text-foreground-700">
          A conectividade ao vivo ainda não é monitorada. O Ocular não exibe equipamento
          &ldquo;online&rdquo; sem heartbeat real — todos aparecem como{" "}
          <strong>{DEVICE_MONITORING_LABEL}</strong>. A recepção DICOM será feita pelo Ocular
          Gateway.
        </p>
      </div>

      {loading ? (
        <div className="space-y-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="h-24 animate-pulse rounded-lg bg-background-100" />
          ))}
        </div>
      ) : error ? (
        <Card className="flex flex-col items-center justify-center px-5 py-16 text-center">
          <i className="ri-error-warning-line mb-3 text-3xl text-foreground-400" />
          <p className="text-sm text-foreground-600">{error}</p>
          <button
            type="button"
            onClick={reload}
            className="mt-4 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
          >
            Tentar novamente
          </button>
        </Card>
      ) : (
        <div className="space-y-4">
          {rows.map((it) => (
            <Card key={it.key}>
              <div className="flex flex-wrap items-center gap-4 p-5">
                <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg bg-background-100 text-foreground-700">
                  <i className={`${it.icon} text-xl`} />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-base font-semibold text-foreground-950">{it.label}</h3>
                    <Badge tone={it.devices.length > 0 ? "primary" : "neutral"}>
                      {it.devices.length > 0 ? `${it.devices.length} equipamento(s)` : "Não configurado"}
                    </Badge>
                  </div>
                  <p className="mt-1 text-sm text-foreground-500">
                    {it.devices.length > 0
                      ? it.devices
                          .map((d) => `${d.manufacturer ?? ""} ${d.model ?? ""}`.trim())
                          .join(" · ")
                      : `Nenhum equipamento usa ${deviceIntegrationLabel(it.key).toLowerCase()}.`}
                  </p>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}