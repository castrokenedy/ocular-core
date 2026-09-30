export interface ReportTemplate {
  id: string;
  exam: string;
  diagnosis: string;
  findings: string;
  impression: string;
  conduct: string;
  active: boolean;
  updatedAt: string;
}

export const examOptions = [
  "Retinografia",
  "Angiofluoresceinografia",
  "Retino e Angio",
  "OCT",
  "Campo Visual",
];

export const diagnosisOptions = [
  "Padrão angiofluor normal",
  "DMRI seca",
  "DMRI úmida",
  "Retinopatia diabética não proliferativa",
  "Retinopatia diabética proliferativa",
  "Retinopatia diabética com laser e edema macular",
  "Coriorretinopatia central serosa",
  "Oclusão da veia central da retina",
  "Oclusão de ramo da veia central da retina",
  "Oclusão da artéria central da retina",
];

export const reportTemplates: ReportTemplate[] = [
  {
    id: "TP-001",
    exam: "Retinografia",
    diagnosis: "Padrão angiofluor normal",
    findings:
      "Papila rósea com contornos nítidos. Mácula com brilho de aspecto fisiológico. Vasos retinianos de calibre e morfologia normais. Ausência de hemorragias, exsudatos ou lesões pigmentadas suspeitas.",
    impression: "Dentro da normalidade. Correlacionar com dados clínicos e demais exames complementares.",
    conduct: "Controle de rotina conforme protocolo clínico.",
    active: true,
    updatedAt: "18/08/2026",
  },
  {
    id: "TP-002",
    exam: "Retinografia",
    diagnosis: "Retinopatia diabética não proliferativa",
    findings:
      "Presença de microaneurismas e hemorragias puntiformes intrarretinianas nos quatro quadrantes. Exsudatos duros esparsos no polo posterior. Ausência de neovascularização. Mácula sem edema clinicamente significativo.",
    impression: "Retinopatia diabética não proliferativa moderada, sem edema macular clinicamente significativo.",
    conduct: "Controle glicêmico rigoroso. Reavaliação oftalmológica em 6 meses com retinografia e OCT.",
    active: true,
    updatedAt: "15/08/2026",
  },
  {
    id: "TP-003",
    exam: "Retinografia",
    diagnosis: "Retinopatia diabética proliferativa",
    findings:
      "Neovascularização de disco e em outras localizações. Hemorragias retinianas difusas em todos os quadrantes. Áreas de isquemia retiniana periférica. Exsudatos duros e microaneurismas associados.",
    impression: "Retinopatia diabética proliferativa com alto risco de complicações.",
    conduct: "Encaminhamento para fotocoagulação a laser. Acompanhamento oftalmológico em 1 a 3 meses.",
    active: true,
    updatedAt: "12/08/2026",
  },
  {
    id: "TP-004",
    exam: "OCT",
    diagnosis: "DMRI seca",
    findings:
      "Espessura macular central dentro dos limites normais. Drusas cuticulares e intermediárias no polo posterior. Epitélio pigmentar da retina com alterações discretas. Ausência de fluido intraretiniano ou subretiniano.",
    impression: "Achados compatíveis com degeneração macular relacionada à idade na forma seca (atrófica incipiente).",
    conduct: "Suplementação antioxidante quando indicada. Acompanhamento com OCT e retinografia a cada 6 meses.",
    active: true,
    updatedAt: "10/08/2026",
  },
  {
    id: "TP-005",
    exam: "OCT",
    diagnosis: "DMRI úmida",
    findings:
      "Presença de fluido subretiniano e intraretiniano no polo posterior. Espessamento macular central com descolamento seroso do epitélio pigmentar. Membrana neovascular subfoveal ativa.",
    impression: "Degeneração macular relacionada à idade na forma úmida (neovascular) ativa.",
    conduct: "Encaminhamento para terapia anti-VEGF intravítrea. Controle mensal com OCT até estabilização.",
    active: true,
    updatedAt: "08/08/2026",
  },
  {
    id: "TP-006",
    exam: "Angiofluoresceinografia",
    diagnosis: "Padrão angiofluor normal",
    findings:
      "Tempo de circulação braço-retina normal. Preenchimento arterial, capilar e venoso sem defeitos. Ausência de hipo ou hiperfluorescência patológica. Mácula com preservação do brilho fisiológico.",
    impression: "Padrão angiofluoresceinográfico dentro da normalidade.",
    conduct: "Correlacionar com dados clínicos e demais exames complementares.",
    active: true,
    updatedAt: "05/08/2026",
  },
  {
    id: "TP-007",
    exam: "OCT",
    diagnosis: "Coriorretinopatia central serosa",
    findings:
      "Descolamento seroso do epitélio neurosensorial na região macular. Presença de líquido subretiniano sem sinais de membrana neovascular. Epitélio pigmentar da retina com alterações focais.",
    impression: "Quadro compatível com coriorretinopatia central serosa.",
    conduct: "Observação clínica. Controle com OCT em 4 a 6 semanas. Investigar fatores de risco associados (corticoide, estresse).",
    active: true,
    updatedAt: "02/08/2026",
  },
  {
    id: "TP-008",
    exam: "Retinografia",
    diagnosis: "Oclusão da veia central da retina",
    findings:
      "Hemorragias retinianas difusas nos quatro quadrantes com aspecto de 'chama de vela'. Dilatação e tortuosidade venosa. Edema de disco óptico. Algodão em ramo esparsos.",
    impression: "Quadro compatível com oclusão da veia central da retina.",
    conduct: "Investigação sistêmica (hipertensão, diabetes, discrasias). Avaliar necessidade de anti-VEGF ou fotocoagulação.",
    active: true,
    updatedAt: "28/07/2026",
  },
  {
    id: "TP-009",
    exam: "Retinografia",
    diagnosis: "Oclusão de ramo da veia central da retina",
    findings:
      "Hemorragias retinianas localizadas em um quadrante, acompanhando a distribuição do ramo venoso acometido. Edema macular associado. Cruzamento arteriovenoso patológico no ponto de oclusão.",
    impression: "Oclusão de ramo da veia central da retina com edema macular.",
    conduct: "Controle de fatores de risco. Considerar anti-VEGF quando houver edema macular clinicamente significativo.",
    active: true,
    updatedAt: "25/07/2026",
  },
  {
    id: "TP-010",
    exam: "Retinografia",
    diagnosis: "Oclusão da artéria central da retina",
    findings:
      "Palidez retiniana difusa com mancha vermelho-cereja na fóvea. Artérias retinianas atenuadas com segmentação da coluna sanguínea. Presença de êmbolo visível em alguns casos.",
    impression: "Oclusão da artéria central da retina — urgência oftalmológica.",
    conduct: "Encaminhamento imediato para serviço de emergência. Investigação de fonte emboligênica e fatores de risco cardiovascular.",
    active: true,
    updatedAt: "20/07/2026",
  },
  {
    id: "TP-011",
    exam: "OCT",
    diagnosis: "Retinopatia diabética com laser e edema macular",
    findings:
      "Presença de edema macular cístico com espessamento central. Cicatrizes de fotocoagulação a laser em média e extrema periferia. Microaneurismas e exsudatos duros residuais no polo posterior.",
    impression: "Retinopatia diabética com edema macular e cicatrizes de laser prévio.",
    conduct: "Avaliar necessidade de anti-VEGF ou corticoide intravítreo. Reavaliação com OCT a cada 1 a 3 meses.",
    active: false,
    updatedAt: "12/07/2026",
  },
];