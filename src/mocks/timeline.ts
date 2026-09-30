export type EventType = "consultation" | "oct" | "retinography" | "report" | "ai" | "retisync";

export interface TimelineEvent {
  id: string;
  year: number;
  date: string;
  type: EventType;
  title: string;
  description: string;
  eye?: "OD" | "OS" | "OU";
  physician: string;
}

export const timelineEvents: TimelineEvent[] = [
  { id: "EV-01", year: 2026, date: "21/08/2026", type: "oct", title: "OCT Mácula — OD", description: "Espessura macular central de 268 µm, estável em relação à visita anterior.", eye: "OD", physician: "Dra. Laura Costa" },
  { id: "EV-02", year: 2026, date: "21/08/2026", type: "ai", title: "Análise Ocular AI", description: "Nenhuma mudança significativa detectada. Confiança de 96%.", eye: "OU", physician: "Ocular AI" },
  { id: "EV-03", year: 2026, date: "12/06/2026", type: "retinography", title: "Retinografia — OU", description: "Fotos de fundo de olho, alterações hipertensivas leves.", eye: "OU", physician: "Dra. Laura Costa" },
  { id: "EV-04", year: 2026, date: "12/06/2026", type: "report", title: "Laudo Assinado", description: "Laudo de avaliação macular finalizado.", eye: "OU", physician: "Dra. Laura Costa" },
  { id: "EV-05", year: 2026, date: "02/02/2026", type: "consultation", title: "Consulta de Retorno", description: "Visita de rotina para monitoramento de glaucoma.", eye: "OU", physician: "Dra. Laura Costa" },
  { id: "EV-06", year: 2025, date: "18/11/2025", type: "retisync", title: "Análise Temporal RetiSync", description: "Alinhamento do OCT baseline e follow-up concluído.", eye: "OD", physician: "RetiSync" },
  { id: "EV-07", year: 2025, date: "30/09/2025", type: "oct", title: "OCT CFNR — OU", description: "Espessura da CFNR dentro dos limites normais.", eye: "OU", physician: "Dra. Laura Costa" },
  { id: "EV-08", year: 2025, date: "14/05/2025", type: "report", title: "Laudo Assinado", description: "Laudo de avaliação de glaucoma finalizado.", eye: "OU", physician: "Dra. Laura Costa" },
  { id: "EV-09", year: 2024, date: "22/10/2024", type: "consultation", title: "Exame Anual", description: "Exame oftalmológico completo com dilatação.", eye: "OU", physician: "Dra. Laura Costa" },
  { id: "EV-10", year: 2024, date: "08/03/2024", type: "retinography", title: "Retinografia — OD", description: "Imagem de fundo de olho de referência adquirida.", eye: "OD", physician: "Dra. Laura Costa" },
  { id: "EV-11", year: 2023, date: "15/07/2023", type: "consultation", title: "Consulta Inicial", description: "Primeira visita. Histórico familiar de glaucoma.", eye: "OU", physician: "Dra. Laura Costa" },
  { id: "EV-12", year: 2023, date: "15/07/2023", type: "oct", title: "OCT Mácula — Baseline", description: "Espessura macular de referência estabelecida.", eye: "OU", physician: "Dra. Laura Costa" },
];