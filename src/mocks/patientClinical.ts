export interface TrendPoint {
  date: string;
  cmt: number;
  rnfl: number;
  iop: number;
}

export const progressionTrend: TrendPoint[] = [
  { date: "Jul 2023", cmt: 272, rnfl: 96, iop: 19 },
  { date: "Mar 2024", cmt: 273, rnfl: 95, iop: 18 },
  { date: "Out 2024", cmt: 270, rnfl: 94, iop: 18 },
  { date: "Mai 2025", cmt: 271, rnfl: 93, iop: 17 },
  { date: "Set 2025", cmt: 269, rnfl: 92, iop: 17 },
  { date: "Fev 2026", cmt: 269, rnfl: 91, iop: 16 },
  { date: "Ago 2026", cmt: 268, rnfl: 90, iop: 16 },
];

export interface MetricDef {
  key: "cmt" | "rnfl" | "iop";
  label: string;
  full: string;
  unit: string;
  color: string;
  target?: number;
  targetLabel?: string;
}

export const metricDefs: MetricDef[] = [
  { key: "cmt", label: "EMC", full: "Espessura Macular Central", unit: "µm", color: "oklch(0.620 0.110 190)" },
  { key: "rnfl", label: "CFNR", full: "Camada de Fibras Nervosas da Retina", unit: "µm", color: "oklch(0.640 0.130 220)" },
  { key: "iop", label: "PIO", full: "Pressão Intraocular", unit: "mmHg", color: "oklch(0.580 0.015 260)", target: 18, targetLabel: "Alvo ≤ 18" },
];

export interface AiAnalysis {
  id: string;
  exam: string;
  modality: string;
  eye: "OD" | "OS" | "OU";
  date: string;
  status: "Concluído" | "Processando" | "Pronto" | "Requer Revisão";
  finding: string;
  confidence: number;
  model: string;
}

export const aiAnalyses: AiAnalysis[] = [
  { id: "AI-2091", exam: "OCT Mácula", modality: "OCT", eye: "OD", date: "21/08/2026", status: "Concluído", finding: "Sem mudança significativa em relação ao estudo anterior", confidence: 96, model: "Macular v3.2" },
  { id: "AI-2087", exam: "OCT CFNR", modality: "OCT", eye: "OU", date: "12/06/2026", status: "Concluído", finding: "CFNR dentro dos limites normais", confidence: 93, model: "Glaucoma v2.8" },
  { id: "AI-2084", exam: "Retinografia Colorida", modality: "Retinografia", eye: "OU", date: "12/06/2026", status: "Concluído", finding: "Alterações hipertensivas leves", confidence: 91, model: "Retinopatia v4.1" },
  { id: "AI-2079", exam: "Retinografia Colorida", modality: "Retinografia", eye: "OS", date: "02/02/2026", status: "Requer Revisão", finding: "Possíveis alterações iniciais de DMRI", confidence: 78, model: "DMRI v2.0" },
];

export interface PatientReport {
  id: string;
  exam: string;
  type: string;
  physician: string;
  partnerDoctor: string;
  status: "Rascunho" | "Aguardando Revisão" | "Assinado" | "Solicitado" | "Entregue";
  date: string;
}

export const patientReports: PatientReport[] = [
  { id: "R-1042", exam: "OCT Mácula", type: "Avaliação macular", physician: "Dra. Laura Costa", partnerDoctor: "Dr. Gabriel Costa de Andrade", status: "Rascunho", date: "21/08/2026" },
  { id: "R-1041", exam: "OCT CFNR", type: "Avaliação de glaucoma", physician: "Dra. Laura Costa", partnerDoctor: "Não Aplicado", status: "Assinado", date: "12/06/2026" },
  { id: "R-1039", exam: "Retinografia Colorida", type: "Triagem de retinopatia", physician: "Dra. Laura Costa", partnerDoctor: "Não Aplicado", status: "Assinado", date: "02/02/2026" },
  { id: "R-1035", exam: "Angiofluoresceinografia", type: "Laudo de angiografia", physician: "Dr. Rafael Nunes", partnerDoctor: "Dra. Fernanda Lima", status: "Entregue", date: "30/09/2025" },
  { id: "R-1033", exam: "Campo Visual", type: "Laudo de campimetria", physician: "Dr. Rafael Nunes", partnerDoctor: "Não Aplicado", status: "Solicitado", date: "02/02/2026" },
];