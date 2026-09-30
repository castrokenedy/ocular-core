export const kpis = [
  { label: "Exames Hoje", value: "24", icon: "ri-scan-2-line", tone: "primary" as const, hint: "6 aguardando captura", to: "/images" },
  { label: "Laudos Pendentes", value: "7", icon: "ri-file-text-line", tone: "accent" as const, hint: "2 vencem hoje", to: "/reports" },
  { label: "Estudos Recebidos", value: "18", icon: "ri-inbox-2-line", tone: "success" as const, hint: "+4 vs ontem", to: "/work-queue" },
  { label: "Estudos Sem Correspondência", value: "3", icon: "ri-user-unfollow-line", tone: "warning" as const, hint: "precisam de identificação", to: "/devices/unmatched" },
  { label: "IA Processando", value: "5", icon: "ri-brain-line", tone: "secondary" as const, hint: "média 42s por estudo", to: "/ocular-ai" },
  { label: "Alertas de Equipamentos", value: "2", icon: "ri-alert-line", tone: "danger" as const, hint: "1 requer ação", to: "/devices" },
];

export const examVolume = [
  { day: "Seg", exams: 18, reports: 9 },
  { day: "Ter", exams: 24, reports: 14 },
  { day: "Qua", exams: 21, reports: 11 },
  { day: "Qui", exams: 29, reports: 17 },
  { day: "Sex", exams: 26, reports: 15 },
  { day: "Sáb", exams: 12, reports: 5 },
  { day: "Dom", exams: 8, reports: 2 },
];

export const modalityDistribution = [
  { name: "OCT", value: 42, color: "oklch(0.62 0.11 190)" },
  { name: "Retinografia", value: 24, color: "oklch(0.64 0.13 220)" },
  { name: "Campo Visual", value: 14, color: "oklch(0.58 0.015 260)" },
  { name: "Angiografia", value: 12, color: "oklch(0.72 0.14 75)" },
  { name: "Outro", value: 8, color: "oklch(0.70 0.02 260)" },
];

export const workQueue = [
  { id: "WQ-1042", patient: "Maria Oliveira", type: "OCT Mácula", status: "Aguardando revisão", priority: "high" as const, time: "12 min" },
  { id: "WQ-1043", patient: "João Silva", type: "Campo Visual", status: "IA processando", priority: "medium" as const, time: "18 min" },
  { id: "WQ-1044", patient: "Ana Costa", type: "Retinografia", status: "Sem correspondência", priority: "high" as const, time: "24 min" },
  { id: "WQ-1045", patient: "Carlos Ferreira", type: "Assinatura de laudo", status: "Aguardando assinatura", priority: "medium" as const, time: "31 min" },
  { id: "WQ-1046", patient: "Beatriz Lima", type: "OCT CFNR", status: "RetiSync na fila", priority: "low" as const, time: "40 min" },
];

export const recentActivity = [
  { id: 1, icon: "ri-scan-2-line", tone: "bg-primary-100 text-primary-700", text: "OCT Mácula concluído para Maria Oliveira", detail: "ZEISS CIRRUS 6000 · Sala 2", time: "há 12 min" },
  { id: 2, icon: "ri-brain-line", tone: "bg-accent-100 text-accent-700", text: "Análise de IA concluída — confiança 96%", detail: "Mapa de espessura retiniana · João Silva", time: "há 25 min" },
  { id: 3, icon: "ri-user-add-line", tone: "bg-emerald-100 text-emerald-700", text: "Nova paciente cadastrada: Ana Costa", detail: "ID do Paciente PT-2087", time: "há 38 min" },
  { id: 4, icon: "ri-file-text-line", tone: "bg-secondary-100 text-secondary-700", text: "Laudo #R-1039 assinado pela Dra. Costa", detail: "Angiografia · Carlos Ferreira", time: "há 1 h" },
  { id: 5, icon: "ri-cpu-line", tone: "bg-amber-100 text-amber-700", text: "Aviso de equipamento: disco em 82%", detail: "TOPCON 3D OCT-1 · Sala 1", time: "há 2 h" },
];

export const deviceStatus = [
  { name: "ZEISS CIRRUS 6000", location: "Sala 2", status: "Conectado" as const, last: "há 2 min" },
  { name: "TOPCON 3D OCT-1", location: "Sala 1", status: "Aviso" as const, last: "há 18 min" },
  { name: "HEIDELBERG Spectralis", location: "Sala 3", status: "Conectado" as const, last: "há 5 min" },
  { name: "Haag-Streit Octopus", location: "Sala 4", status: "Offline" as const, last: "há 3 h" },
];