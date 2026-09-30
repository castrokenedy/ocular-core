export interface Report {
  id: string;
  patient: string;
  exam: string;
  type: string;
  physician: string;
  partnerDoctor: string;
  status: "Rascunho" | "Aguardando Revisão" | "Assinado" | "Solicitado" | "Entregue";
  updated: string;
  requestedDate?: string;
  finalizedDate?: string;
  deliveredDate?: string;
  examDate: string;
  findings?: string;
  impression?: string;
  conduct?: string;
}

export const reports: Report[] = [
  {
    id: "R-1042",
    patient: "Maria Oliveira",
    exam: "OCT Mácula",
    type: "Avaliação macular",
    physician: "Dra. Laura Costa",
    partnerDoctor: "Dr. Gabriel Costa de Andrade",
    status: "Rascunho",
    updated: "há 12 min",
    examDate: "21/08/2026",
    findings:
      "Avaliação macular: espessura macular central dentro dos limites normais (EMC 268 µm). Sem evidência de fluido intraretiniano ou subretiniano. Epitélio pigmentar da retina íntegro. Ausência de membrana epirretiniana ou buraco macular.",
    impression: "Sem alterações significativas em relação ao estudo anterior.",
    conduct: "Recomendado retorno de rotina em 6 meses.",
  },
  {
    id: "R-1041",
    patient: "Carlos Ferreira",
    exam: "Angiofluoresceinografia",
    type: "Laudo de angiografia",
    physician: "Dra. Laura Costa",
    partnerDoctor: "Dra. Fernanda Lima",
    status: "Aguardando Revisão",
    updated: "há 1 h",
    requestedDate: "01/08/2026",
    examDate: "30/09/2025",
    findings:
      "Preenchimento coroidal normal. Áreas de hiperfluorescência por defeito em janela na região macular. Sem extravasamento ativo ou vazamento tardio. Vasculatura retiniana sem sinais de oclusão.",
    impression: "Alterações pigmentares maculares compatíveis com DMRI seca.",
    conduct: "Seguimento semestral com OCT e retinografia.",
  },
  {
    id: "R-1040",
    patient: "João Silva",
    exam: "Campo Visual",
    type: "Laudo de campimetria",
    physician: "Dr. Rafael Nunes",
    partnerDoctor: "Não Aplicado",
    status: "Solicitado",
    updated: "há 2 h",
    requestedDate: "21/08/2026",
    examDate: "02/02/2026",
    findings:
      "Escotoma arqueado inferior no olho direito. Índices de confiabilidade adequados (fixação preservada). MD -4.2 dB, PSD 3.8 dB. Olho esquerdo dentro dos limites normais.",
    impression: "Defeito campimétrico compatível com glaucoma em olho direito.",
    conduct: "Ajustar terapia hipotensora e repetir campo visual em 3 meses.",
  },
  {
    id: "R-1039",
    patient: "Carlos Ferreira",
    exam: "Retinografia Colorida",
    type: "Triagem de retinopatia",
    physician: "Dra. Laura Costa",
    partnerDoctor: "Não Aplicado",
    status: "Assinado",
    updated: "há 3 h",
    finalizedDate: "03/08/2026",
    examDate: "12/06/2026",
    findings:
      "Disco óptico com bordas nítidas. Relação escavação/disco 0.3 OU. Mácula com brilho preservado. Vasos retinianos sem cruzes patológicas. Ausência de hemorragias ou exsudatos.",
    impression: "Retinografia sem alterações relevantes.",
    conduct: "Controle anual de rotina.",
  },
  {
    id: "R-1038",
    patient: "Ana Costa",
    exam: "OCT CFNR",
    type: "Avaliação de glaucoma",
    physician: "Dr. Rafael Nunes",
    partnerDoctor: "Não Aplicado",
    status: "Entregue",
    updated: "Ontem",
    finalizedDate: "05/08/2026",
    deliveredDate: "06/08/2026",
    examDate: "12/06/2026",
    findings:
      "Camada de fibras nervosas da retina dentro dos limites normais em ambos os olhos (CFNR média 95 µm OD, 94 µm OS). Anel neurorretiniano preservado. Sem perda progressiva comparada ao estudo anterior.",
    impression: "Sem evidência de neuropatia óptica glaucomatosa.",
    conduct: "Reavaliação em 12 meses.",
  },
  {
    id: "R-1037",
    patient: "Beatriz Lima",
    exam: "OCT Mácula",
    type: "Avaliação macular",
    physician: "Dra. Laura Costa",
    partnerDoctor: "Não Aplicado",
    status: "Aguardando Revisão",
    updated: "Ontem",
    requestedDate: "15/08/2026",
    examDate: "21/08/2026",
    findings:
      "Espessura macular central dentro dos limites normais. Interface vítreo-retiniana sem tração. Drusas cuticulares esparsas no polo posterior sem alteração do EPR.",
    impression: "Achados compatíveis com DMRI inicial.",
    conduct: "Suplementação antioxidante e seguimento em 6 meses.",
  },
];