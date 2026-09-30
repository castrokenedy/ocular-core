import { octMacula, octRnfl, fundusRight, fundusLeft, visualField, angiography, octMaculaFull, octRnflFull, fundusRightFull, fundusLeftFull, visualFieldFull, angiographyFull } from "./images";

export interface Exam {
  id: string;
  type: string;
  modality: "OCT" | "Retinografia" | "Campo Visual" | "Angiografia" | "Outro";
  date: string;
  device: string;
  eye: "OD" | "OS" | "OU";
  status: "Concluído" | "Processando" | "Aguardando Revisão";
  thumbnail: string;
  fullImage: string;
  reportStatus: "Assinado" | "Rascunho" | "Pendente" | "Solicitado" | "Entregue";
  aiStatus: "Concluído" | "Processando" | "Pronto";
  aiConfidence?: number;
  partnerDoctor?: string;
  fileserver: string;
  sessionId: string;
}

export const patientExams: Exam[] = [
  {
    id: "EX-5012",
    type: "OCT Mácula",
    modality: "OCT",
    date: "21/08/2026",
    device: "TOPCON DRI-Triton",
    eye: "OD",
    status: "Concluído",
    thumbnail: octMacula,
    fullImage: octMaculaFull,
    reportStatus: "Rascunho",
    aiStatus: "Concluído",
    aiConfidence: 96,
    partnerDoctor: "Dr. Gabriel Costa de Andrade",
    fileserver: "Storage Laudo GB",
    sessionId: "SESS-20260821",
  },
  {
    id: "EX-5011",
    type: "OCT CFNR",
    modality: "OCT",
    date: "12/06/2026",
    device: "TOPCON DRI-Triton",
    eye: "OU",
    status: "Concluído",
    thumbnail: octRnfl,
    fullImage: octRnflFull,
    reportStatus: "Assinado",
    aiStatus: "Concluído",
    aiConfidence: 93,
    partnerDoctor: "Não Aplicado",
    fileserver: "Gabriel",
    sessionId: "SESS-20260612",
  },
  {
    id: "EX-5010",
    type: "Retinografia Colorida",
    modality: "Retinografia",
    date: "12/06/2026",
    device: "TOPCON Ultra-Widefield Daytona",
    eye: "OD",
    status: "Concluído",
    thumbnail: fundusRight,
    fullImage: fundusRightFull,
    reportStatus: "Assinado",
    aiStatus: "Concluído",
    aiConfidence: 91,
    partnerDoctor: "Não Aplicado",
    fileserver: "Gabriel",
    sessionId: "SESS-20260612",
  },
  {
    id: "EX-5009",
    type: "Retinografia Colorida",
    modality: "Retinografia",
    date: "02/02/2026",
    device: "TOPCON Ultra-Widefield Daytona",
    eye: "OS",
    status: "Concluído",
    thumbnail: fundusLeft,
    fullImage: fundusLeftFull,
    reportStatus: "Assinado",
    aiStatus: "Concluído",
    aiConfidence: 88,
    partnerDoctor: "Não Aplicado",
    fileserver: "Gabriel",
    sessionId: "SESS-20260202",
  },
  {
    id: "EX-5008",
    type: "Campo Visual",
    modality: "Campo Visual",
    date: "02/02/2026",
    device: "Haag-Streit Octopus 900",
    eye: "OU",
    status: "Concluído",
    thumbnail: visualField,
    fullImage: visualFieldFull,
    reportStatus: "Rascunho",
    aiStatus: "Pronto",
    partnerDoctor: "Não Aplicado",
    fileserver: "Gabriel",
    sessionId: "SESS-20260202",
  },
  {
    id: "EX-5007",
    type: "Angiofluoresceinografia",
    modality: "Angiografia",
    date: "30/09/2025",
    device: "HEIDELBERG Spectralis HRA",
    eye: "OD",
    status: "Concluído",
    thumbnail: angiography,
    fullImage: angiographyFull,
    reportStatus: "Assinado",
    aiStatus: "Concluído",
    aiConfidence: 90,
    partnerDoctor: "Dra. Fernanda Lima",
    fileserver: "Storage Laudo GB",
    sessionId: "SESS-20250930",
  },
];

/** Agrupa exames por sessionId (sessão de visita) */
export function groupExamsBySession(exams: Exam[]) {
  const groups = new Map<string, Exam[]>();
  for (const exam of exams) {
    if (!groups.has(exam.sessionId)) groups.set(exam.sessionId, []);
    groups.get(exam.sessionId)!.push(exam);
  }
  return Array.from(groups.entries()).map(([sessionId, items]) => ({
    sessionId,
    sessionDate: items[0].date,
    exams: items,
  }));
}