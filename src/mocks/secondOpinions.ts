export type SecondOpinionStatus =
  | "Aguardando Consentimento"
  | "Aguardando Especialista"
  | "Em Análise"
  | "Parecer Emitido"
  | "Concluído";

export interface SecondOpinionRequest {
  id: string;
  patient: string;
  exams: string[];
  requestingPhysician: string;
  specialist: string;
  status: SecondOpinionStatus;
  value: number;
  date: string;
  platformFeePct: number;
  parecer?: string;
  consentExpiry?: string;
}

export const secondOpinions: SecondOpinionRequest[] = [
  {
    id: "SO-2041",
    patient: "Maria Oliveira",
    exams: ["OCT Mácula — OD", "Retinografia Colorida — OU"],
    requestingPhysician: "Dra. Laura Costa",
    specialist: "Dr. Eduardo Vasconcelos",
    status: "Em Análise",
    value: 850,
    date: "20/08/2026",
    platformFeePct: 20,
    consentExpiry: "20/09/2026",
  },
  {
    id: "SO-2040",
    patient: "Carlos Ferreira",
    exams: ["Angiofluoresceinografia — OD", "OCT Mácula — OD"],
    requestingPhysician: "Dr. Rafael Nunes",
    specialist: "Dra. Beatriz Montenegro",
    status: "Aguardando Especialista",
    value: 1100,
    date: "19/08/2026",
    platformFeePct: 20,
    consentExpiry: "19/09/2026",
  },
  {
    id: "SO-2039",
    patient: "Beatriz Lima",
    exams: ["OCT CFNR — OU", "Campo Visual — OU"],
    requestingPhysician: "Dra. Laura Costa",
    specialist: "Dr. Eduardo Vasconcelos",
    status: "Parecer Emitido",
    value: 900,
    date: "15/08/2026",
    platformFeePct: 20,
    parecer:
      "O padrão de perda da camada de fibras nervosas e o defeito campimétrico são compatíveis com glaucoma primário de ângulo aberto em fase inicial. Sugiro manutenção da terapia hipotensora atual e reavaliação em 4 meses.",
  },
  {
    id: "SO-2038",
    patient: "João Silva",
    exams: ["Retinografia Colorida — OU"],
    requestingPhysician: "Dr. Rafael Nunes",
    specialist: "Dr. Henrique Tavares",
    status: "Concluído",
    value: 600,
    date: "08/08/2026",
    platformFeePct: 20,
    parecer:
      "Sem sinais de retinopatia em atividade. Quadro hipertensivo leve controlado. Conduta conservadora mantida.",
  },
  {
    id: "SO-2037",
    patient: "Ana Costa",
    exams: ["OCT Mácula — OD"],
    requestingPhysician: "Dra. Laura Costa",
    specialist: "Dra. Beatriz Montenegro",
    status: "Aguardando Consentimento",
    value: 950,
    date: "21/08/2026",
    platformFeePct: 20,
  },
];

export interface Specialist {
  id: string;
  name: string;
  crm: string;
  specialty: string;
  subspecialty: string;
  rating: number;
  avgResponseTime: string;
  value: number;
}

export const specialists: Specialist[] = [
  {
    id: "SP-01",
    name: "Dr. Eduardo Vasconcelos",
    crm: "CRM-SP 112456",
    specialty: "Retina e Vítreo",
    subspecialty: "DMRI e doenças maculares",
    rating: 4.9,
    avgResponseTime: "36 h",
    value: 850,
  },
  {
    id: "SP-02",
    name: "Dra. Beatriz Montenegro",
    crm: "CRM-SP 137820",
    specialty: "Retina e Vítreo",
    subspecialty: "Doenças vasculares da retina",
    rating: 4.8,
    avgResponseTime: "48 h",
    value: 1100,
  },
  {
    id: "SP-03",
    name: "Dr. Henrique Tavares",
    crm: "CRM-MG 74521",
    specialty: "Glaucoma",
    subspecialty: "Neuropatia óptica glaucomatosa",
    rating: 4.7,
    avgResponseTime: "24 h",
    value: 700,
  },
  {
    id: "SP-04",
    name: "Dra. Patrícia Nogueira",
    crm: "CRM-RJ 98712",
    specialty: "Uveítes",
    subspecialty: "Doenças inflamatórias oculares",
    rating: 4.6,
    avgResponseTime: "72 h",
    value: 900,
  },
];