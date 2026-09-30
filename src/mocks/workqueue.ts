export interface QueueItem {
  id: string;
  category: string;
  patient: string;
  detail: string;
  modality: string;
  time: string;
  action: string;
  tone: "primary" | "accent" | "warning" | "danger" | "secondary";
}

export const queueGroups = [
  {
    title: "Estudos aguardando processamento",
    icon: "ri-loader-4-line",
    items: [
      { id: "WQ-1042", patient: "Maria Oliveira", detail: "OCT Mácula — OD", modality: "OCT", time: "12 min", action: "Processar", tone: "primary" as const },
      { id: "WQ-1043", patient: "João Silva", detail: "Campo Visual — OU", modality: "Campo Visual", time: "18 min", action: "Processar", tone: "primary" as const },
    ],
  },
  {
    title: "Estudos sem correspondência",
    icon: "ri-user-unfollow-line",
    items: [
      { id: "WQ-1044", patient: "Paciente desconhecido", detail: "Retinografia — OD", modality: "Retinografia", time: "24 min", action: "Vincular", tone: "warning" as const },
    ],
  },
  {
    title: "Laudos aguardando assinatura",
    icon: "ri-file-text-line",
    items: [
      { id: "WQ-1045", patient: "Carlos Ferreira", detail: "Laudo de angiografia", modality: "Angiografia", time: "31 min", action: "Revisar", tone: "accent" as const },
    ],
  },
  {
    title: "IA pendente",
    icon: "ri-brain-line",
    items: [
      { id: "WQ-1047", patient: "Beatriz Lima", detail: "OCT CFNR — OU", modality: "OCT", time: "40 min", action: "Executar IA", tone: "secondary" as const },
    ],
  },
  {
    title: "RetiSync pendente",
    icon: "ri-time-line",
    items: [
      { id: "WQ-1048", patient: "Ricardo Santos", detail: "Alinhamento temporal", modality: "OCT", time: "1 h", action: "Analisar", tone: "secondary" as const },
    ],
  },
  {
    title: "Avisos de equipamentos",
    icon: "ri-alert-line",
    items: [
      { id: "WQ-1049", patient: "TOPCON 3D OCT-1", detail: "Disco em 82%", modality: "Equipamento", time: "2 h", action: "Inspecionar", tone: "danger" as const },
    ],
  },
];