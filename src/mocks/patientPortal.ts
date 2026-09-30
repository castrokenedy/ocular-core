export interface PortalExam {
  id: string;
  type: string;
  modality: string;
  date: string;
  eye: string;
  status: "Concluído" | "Em análise" | "Agendado";
}

export const portalPatient = {
  name: "Maria Oliveira",
  email: "maria.oliveira@email.com",
  dob: "12/04/1958",
};

export const portalNotifications = [
  { id: 1, icon: "ri-file-text-line", tone: "text-primary-600", title: "Laudo disponível", desc: "Seu laudo de OCT Mácula já está disponível para visualização.", time: "hoje" },
  { id: 2, icon: "ri-calendar-line", tone: "text-accent-600", title: "Consulta agendada", desc: "Retorno com a Dra. Laura Costa em 15/09/2026 às 14h.", time: "ontem" },
  { id: 3, icon: "ri-shield-check-line", tone: "text-secondary-600", title: "Compartilhamento ativo", desc: "Seus exames foram compartilhados para segunda opinião.", time: "há 3 dias" },
];

export const portalAppointments = [
  { id: "AG-01", title: "Retorno — Dra. Laura Costa", date: "15/09/2026", time: "14:00", location: "Retina Institute — Sala 2" },
];

export const portalExams: PortalExam[] = [
  { id: "EX-5012", type: "Tomografia de coerência óptica (OCT)", modality: "OCT", date: "21/08/2026", eye: "Olho direito", status: "Concluído" },
  { id: "EX-5011", type: "Tomografia do nervo óptico", modality: "OCT", date: "12/06/2026", eye: "Ambos os olhos", status: "Concluído" },
  { id: "EX-5010", type: "Fotografia do fundo do olho", modality: "Retinografia", date: "12/06/2026", eye: "Olho direito", status: "Concluído" },
  { id: "EX-5009", type: "Fotografia do fundo do olho", modality: "Retinografia", date: "02/02/2026", eye: "Olho esquerdo", status: "Concluído" },
  { id: "EX-5008", type: "Campo visual", modality: "Campo Visual", date: "02/02/2026", eye: "Ambos os olhos", status: "Concluído" },
  { id: "EX-5007", type: "Angiografia fluorescente", modality: "Angiografia", date: "30/09/2025", eye: "Olho direito", status: "Concluído" },
];

export const portalReports = [
  {
    id: "R-1042",
    exam: "Tomografia de coerência óptica (OCT)",
    date: "21/08/2026",
    physician: "Dra. Laura Costa",
    status: "Disponível",
    summary: "Seus exames não mostraram alterações significativas em relação ao exame anterior.",
  },
  {
    id: "R-1039",
    exam: "Fotografia do fundo do olho",
    date: "12/06/2026",
    physician: "Dra. Laura Costa",
    status: "Disponível",
    summary: "Exame do fundo do olho sem alterações relevantes. Manter acompanhamento de rotina.",
  },
  {
    id: "R-1035",
    exam: "Angiografia fluorescente",
    date: "30/09/2025",
    physician: "Dr. Rafael Nunes",
    status: "Disponível",
    summary: "Exame de contraste sem sinais de atividade da doença. Seguimento mantido.",
  },
];

export interface PortalTimelineEvent {
  date: string;
  title: string;
  description: string;
  type: "consulta" | "exame" | "laudo";
}

export const portalTimeline: PortalTimelineEvent[] = [
  {
    date: "21/08/2026",
    title: "Exame de OCT realizado",
    description: "Você fez a tomografia da mácula. O exame foi concluído e o laudo está em preparação.",
    type: "exame",
  },
  {
    date: "12/06/2026",
    title: "Consulta com a Dra. Laura Costa",
    description: "Consulta de acompanhamento. O médico avaliou seus exames e manteve o tratamento atual.",
    type: "consulta",
  },
  {
    date: "12/06/2026",
    title: "Exames de imagem realizados",
    description: "Foram feitos a tomografia do nervo óptico e a fotografia do fundo do olho.",
    type: "exame",
  },
  {
    date: "02/02/2026",
    title: "Exame de campo visual",
    description: "Teste que avalia a extensão da sua visão periférica.",
    type: "exame",
  },
  {
    date: "30/09/2025",
    title: "Angiografia fluorescente",
    description: "Exame com contraste para avaliar a circulação dos vasos da retina.",
    type: "exame",
  },
];

export interface PortalShare {
  id: string;
  recipient: string;
  purpose: string;
  grantedDate: string;
  expiresDate: string;
  status: "Ativo" | "Expirado" | "Revogado";
}

export const portalShares: PortalShare[] = [
  {
    id: "SH-01",
    recipient: "Dr. Eduardo Vasconcelos",
    purpose: "Segunda opinião sobre a tomografia da mácula",
    grantedDate: "20/08/2026",
    expiresDate: "20/09/2026",
    status: "Ativo",
  },
  {
    id: "SH-02",
    recipient: "Clínica Retina Paulista",
    purpose: "Encaminhamento para avaliação",
    grantedDate: "10/07/2026",
    expiresDate: "10/08/2026",
    status: "Expirado",
  },
];

export interface PortalRequest {
  id: string;
  type: string;
  description: string;
  date: string;
  status: "Em andamento" | "Concluída" | "Recusada";
}

export const portalRequests: PortalRequest[] = [
  {
    id: "RQ-01",
    type: "Segunda opinião",
    description: "Solicitação de segunda opinião sobre a tomografia da mácula com o Dr. Eduardo Vasconcelos.",
    date: "20/08/2026",
    status: "Em andamento",
  },
  {
    id: "RQ-02",
    type: "Cópia de exame",
    description: "Solicitação de cópia dos exames de imagem realizados em junho de 2026.",
    date: "05/07/2026",
    status: "Concluída",
  },
];