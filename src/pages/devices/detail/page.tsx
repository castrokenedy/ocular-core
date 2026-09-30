import { Link, useParams } from "react-router-dom";
import PageHeader from "@/components/feature/PageHeader";
import Card, { CardHeader } from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { useAsyncData } from "@/hooks/useAsyncData";
import { getDevice } from "@/services/devices.service";
import { DEVICE_MONITORING_LABEL, deviceIntegrationLabel } from "@/lib/imagingStatus";
import { formatDateTimePtBr } from "@/lib/clinicalIds";
import type { Device } from "@/types/clinical";

export default function DeviceDetail() {
  const { id } = useParams();
  const state = useAsyncData<Device | null>(() => (id ? getDevice(id) : Promise.resolve(null)), [id]);
  const device = state.data;

  if (state.loading) {
    return (
      <div className="mx-auto max-w-[1200px]">
        <PageHeader crumbs={[{ label: "Equipamentos", to: "/devices" }, { label: "…" }]} title="Carregando equipamento…" />
        <div className="h-64 animate-pulse rounded-lg bg-background-100" />
      </div>
    );
  }

  if (state.error || !device) {
    return (
      <div className="mx-auto max-w-[1200px]">
        <PageHeader crumbs={[{ label: "Equipamentos", to: "/devices" }, { label: "Não encontrado" }]} title="Equipamento não encontrado" />
        <Card className="p-10 text-center">
          <p className="text-sm text-foreground-500">
            {state.error ?? "O equipamento solicitado não existe."}
          </p>
          <Link to="/devices" className="mt-3 inline-block text-sm font-medium text-primary-600 hover:text-primary-700">
            Voltar para equipamentos
          </Link>
        </Card>
      </div>
    );
  }

  const integration = device.integration_type ?? device.integration;

  const fields: Array<{ label: string; value: string; mono?: boolean }> = [
    { label: "Fabricante", value: device.manufacturer ?? "—" },
    { label: "Modelo", value: device.model ?? "—" },
    { label: "Número de série", value: device.serial ?? "—", mono: true },
    { label: "Modalidade", value: device.modality ?? "—" },
    { label: "Unidade", value: device.unit ?? "—" },
    { label: "Sala", value: device.room ?? "—" },
    { label: "Integração", value: deviceIntegrationLabel(integration) },
    { label: "Station Name", value: device.station_name ?? "—", mono: true },
    { label: "AE Title", value: device.ae_title ?? "—", mono: true },
    { label: "Endereço IP", value: device.ip_address ?? "—", mono: true },
    {
      label: "Última comunicação registrada",
      value: device.last_seen_at ? formatDateTimePtBr(device.last_seen_at) : device.last_communication ?? "—",
    },
  ];

  return (
    <div className="mx-auto max-w-[1200px]">
      <PageHeader
        crumbs={[{ label: "Imagem" }, { label: "Equipamentos", to: "/devices" }, { label: device.manufacturer ?? "Equipamento" }]}
        title={`${device.manufacturer ?? "Equipamento"} ${device.model ?? ""}`.trim()}
        subtitle={`${device.unit ?? ""}${device.room ? ` · ${device.room}` : ""}`}
        actions={
          <Link
            to={`/marketplace/announce/${device.id}`}
            className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
          >
            <i className="ri-store-2-line mr-1.5" /> Anunciar no Marketplace
          </Link>
        }
      />

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          <Card>
            <CardHeader title="Informações do equipamento" />
            <div className="grid grid-cols-2 gap-4 p-5 sm:grid-cols-3">
              {fields.map((f) => (
                <div key={f.label}>
                  <p className="text-xs text-foreground-500">{f.label}</p>
                  <p className={`mt-0.5 text-sm font-medium text-foreground-900 ${f.mono ? "font-mono text-xs" : ""}`}>
                    {f.value}
                  </p>
                </div>
              ))}
            </div>
            <div className="flex items-center gap-2 border-t border-background-200 px-5 py-4">
              <span className="text-sm text-foreground-600">Conectividade:</span>
              <Badge tone="neutral" dot>{DEVICE_MONITORING_LABEL}</Badge>
              <span className="text-xs text-foreground-400">
                O Ocular ainda não recebe heartbeat deste equipamento.
              </span>
            </div>
          </Card>

          <Card>
            <CardHeader
              title="Ingestão de imagem"
              subtitle="Como os estudos deste equipamento chegam ao Ocular"
            />
            <div className="p-5">
              <div className="flex flex-wrap items-center gap-2 text-sm text-foreground-700">
                <span className="flex h-9 w-9 items-center justify-center rounded-md bg-background-100">
                  <i className="ri-route-line text-foreground-500" />
                </span>
                <span>Equipamento</span>
                <i className="ri-arrow-right-line text-foreground-400" />
                <span>Ocular Gateway</span>
                <i className="ri-arrow-right-line text-foreground-400" />
                <span>Imaging Core</span>
              </div>
              <p className="mt-4 text-xs leading-relaxed text-foreground-500">
                A recepção DICOM/C-STORE será feita pelo <strong>Ocular Gateway</strong>, nunca pelo navegador.
                Enquanto o gateway não estiver ativo, os estudos podem ser importados manualmente e
                resolvidos em <Link to="/devices/unmatched" className="font-medium text-primary-600 hover:text-primary-700">Estudos Sem Correspondência</Link>.
              </p>
            </div>
          </Card>
        </div>

        <Card className="h-fit">
          <CardHeader title="Status da integração" />
          <div className="space-y-4 p-5">
            <div className="rounded-lg border border-background-200 bg-background-50 p-4">
              <p className="text-xs text-foreground-500">Tipo de integração</p>
              <p className="mt-1 text-sm font-semibold text-foreground-900">
                {deviceIntegrationLabel(integration)}
              </p>
            </div>
            <div className="rounded-lg border border-background-200 bg-background-50 p-4">
              <p className="text-xs text-foreground-500">Monitoramento</p>
              <p className="mt-1 text-sm font-semibold text-foreground-900">{DEVICE_MONITORING_LABEL}</p>
            </div>
            <p className="text-xs leading-relaxed text-foreground-500">
              O status de manutenção e o histórico de intervenções serão habilitados quando o
              equipamento passar a enviar telemetria real.
            </p>
          </div>
        </Card>
      </div>
    </div>
  );
}