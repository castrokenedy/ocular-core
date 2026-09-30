import { Link } from "react-router-dom";
import Card, { CardHeader } from "@/components/base/Card";
import Badge from "@/components/base/Badge";
import { useAsyncData } from "@/hooks/useAsyncData";
import { supabase } from "@/lib/supabase";
import { listDevices, isDeviceConfigured } from "@/services/devices.service";
import { formatDateTimePtBr } from "@/lib/clinicalIds";
import { DEVICE_MONITORING_LABEL, imagingStatusMeta, imagingSourceLabel } from "@/lib/imagingStatus";
import type { ImagingStudy } from "@/types/imaging";
import type { Device } from "@/types/clinical";

interface ActivityRow {
  id: string;
  title: string;
  detail: string;
  time: string;
  icon: string;
  tone: string;
  to: string;
}

async function loadImagingActivity(): Promise<ActivityRow[]> {
  const { data, error } = await supabase
    .from("imaging_studies")
    .select("id, patient_id, patient_name_raw, modality, study_description, source, status, received_at, accession_number")
    .order("received_at", { ascending: false })
    .limit(8);
  if (error) throw error;

  return ((data ?? []) as ImagingStudy[]).map((s) => {
    const meta = imagingStatusMeta(s.status);
    const who = s.patient_name_raw ?? "Paciente não identificado";
    return {
      id: s.id,
      title: `${s.study_description ?? s.modality ?? "Estudo de imagem"}`,
      detail: `${who} · ${imagingSourceLabel(s.source)}${s.accession_number ? ` · ${s.accession_number}` : ""}`,
      time: formatDateTimePtBr(s.received_at),
      icon: meta.icon,
      tone:
        meta.tone === "warning"
          ? "bg-amber-100 text-amber-700"
          : meta.tone === "danger"
          ? "bg-rose-100 text-rose-700"
          : "bg-primary-100 text-primary-700",
      to: s.patient_id ? `/patients/${s.patient_id}` : "/devices/unmatched",
    };
  });
}

export default function ActivityAndDevices() {
  const activityState = useAsyncData<ActivityRow[]>(() => loadImagingActivity(), []);
  const devicesState = useAsyncData<Device[]>(() => listDevices(), []);

  const activity = activityState.data ?? [];
  const devices = (devicesState.data ?? []).slice(0, 6);

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      {/* Recent imaging activity */}
      <Card>
        <CardHeader
          title="Atividade de Imagem Recente"
          subtitle="Estudos recebidos no Imaging Core"
          action={
            <Link
              to="/devices/unmatched"
              className="whitespace-nowrap text-xs font-semibold text-primary-600 hover:text-primary-700"
            >
              Ver estudos <i className="ri-arrow-right-line ml-1" />
            </Link>
          }
        />
        {activityState.loading ? (
          <div className="flex items-center justify-center py-14">
            <div className="h-7 w-7 animate-spin rounded-full border-2 border-primary-300 border-t-primary-600" />
          </div>
        ) : activityState.error ? (
          <div className="px-5 py-12 text-center">
            <p className="text-sm text-foreground-600">{activityState.error}</p>
            <button
              type="button"
              onClick={activityState.reload}
              className="mt-3 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
            >
              Tentar novamente
            </button>
          </div>
        ) : activity.length === 0 ? (
          <div className="px-5 py-12 text-center">
            <i className="ri-inbox-2-line mb-2 text-2xl text-foreground-300" />
            <p className="text-sm text-foreground-500">Nenhuma atividade de imagem registrada.</p>
          </div>
        ) : (
          <ul className="px-5 py-3">
            {activity.map((a) => (
              <li key={a.id} className="relative flex gap-3 pb-5 last:pb-0">
                <Link to={a.to} className="z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full">
                  <span className={`flex h-8 w-8 items-center justify-center rounded-full ${a.tone}`}>
                    <i className={`${a.icon} text-sm`} />
                  </span>
                </Link>
                <div className="min-w-0 pt-0.5">
                  <p className="truncate text-sm font-medium text-foreground-900">{a.title}</p>
                  <p className="truncate text-xs text-foreground-500">{a.detail}</p>
                  <p className="mt-0.5 text-[11px] text-foreground-400">{a.time}</p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>

      {/* Device status */}
      <Card>
        <CardHeader
          title="Equipamentos"
          subtitle="Cadastro e integração"
          action={
            <Link
              to="/devices"
              className="whitespace-nowrap text-xs font-semibold text-primary-600 hover:text-primary-700"
            >
              Ver todos <i className="ri-arrow-right-line ml-1" />
            </Link>
          }
        />
        {devicesState.loading ? (
          <div className="flex items-center justify-center py-14">
            <div className="h-7 w-7 animate-spin rounded-full border-2 border-primary-300 border-t-primary-600" />
          </div>
        ) : devicesState.error ? (
          <div className="px-5 py-12 text-center">
            <p className="text-sm text-foreground-600">{devicesState.error}</p>
            <button
              type="button"
              onClick={devicesState.reload}
              className="mt-3 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
            >
              Tentar novamente
            </button>
          </div>
        ) : devices.length === 0 ? (
          <div className="px-5 py-12 text-center">
            <p className="text-sm text-foreground-500">Nenhum equipamento cadastrado.</p>
          </div>
        ) : (
          <ul className="divide-y divide-background-200">
            {devices.map((d) => (
              <li key={d.id} className="flex items-center gap-4 px-5 py-3">
                <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-background-100 text-foreground-500">
                  <i className="ri-cpu-line text-base" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-foreground-900">
                    {d.manufacturer} {d.model}
                  </p>
                  <p className="text-xs text-foreground-500">
                    {d.unit ?? "—"} · {d.room ?? "—"}
                  </p>
                </div>
                <Badge tone={isDeviceConfigured(d) ? "primary" : "neutral"}>
                  {isDeviceConfigured(d) ? DEVICE_MONITORING_LABEL : "Não configurado"}
                </Badge>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}