export type ListingCondition = "Novo" | "Seminovo" | "Usado" | "Recondicionado";

export interface MaintenanceEntry {
  date: string;
  desc: string;
}

export interface MarketplaceListing {
  id: string;
  type: "equipamento" | "servico";
  category?: string;
  manufacturer: string;
  model: string;
  ageYears: number;
  examCount: number;
  maintenanceStatus: string;
  condition: ListingCondition;
  price: number;
  unit: string;
  location: string;
  photo: string;
  description: string;
  maintenanceHistory: MaintenanceEntry[];
  contact: { name: string; phone: string; email: string };
  serviceSubcategory?: string;
}

export const marketplaceListings: MarketplaceListing[] = [
  {
    id: "MK-301",
    type: "equipamento",
    manufacturer: "TOPCON",
    model: "DRI-Triton",
    ageYears: 3,
    examCount: 48210,
    maintenanceStatus: "Em dia",
    condition: "Seminovo",
    price: 185000,
    unit: "Retina Institute",
    location: "São Paulo, SP",
    photo: "https://readdy.ai/api/search-image?query=Modern%20ophthalmic%20optical%20coherence%20tomography%20OCT%20scanner%20device%20with%20chin%20rest%20and%20monitor%20screen%20in%20a%20clean%20clinical%20room%20professional%20medical%20equipment%20product%20photography%20neutral%20light%20background%20soft%20shadows&width=1200&height=800&seq=marketplace-oct-01&orientation=landscape",
    description:
      "OCT de domínio espectral TOPCON DRI-Triton em excelente estado. Manutenção preventiva em dia, com histórico completo de uso. Ideal para clínicas de retina que buscam alta produtividade.",
    maintenanceHistory: [
      { date: "Ago 2026", desc: "Calibração preventiva e atualização de firmware" },
      { date: "Fev 2026", desc: "Substituição de fonte de luz" },
      { date: "Ago 2025", desc: "Manutenção preventiva semestral" },
    ],
    contact: { name: "Equipe Retina Institute", phone: "(11) 3456-7890", email: "patrimonio@retinainstitute.com.br" },
  },
  {
    id: "MK-302",
    type: "equipamento",
    manufacturer: "HEIDELBERG",
    model: "Spectralis HRA",
    ageYears: 5,
    examCount: 92145,
    maintenanceStatus: "Revisão agendada",
    condition: "Usado",
    price: 240000,
    unit: "Instituto da Visão Jardins",
    location: "São Paulo, SP",
    photo: "https://readdy.ai/api/search-image?query=Heidelberg%20Spectralis%20ophthalmic%20imaging%20system%20with%20combined%20OCT%20and%20angiography%20module%20medical%20device%20on%20a%20desk%20in%20a%20dark%20ophthalmology%20room%20professional%20equipment%20photography%20clean%20neutral%20background&width=1200&height=800&seq=marketplace-spectralis-02&orientation=landscape",
    description:
      "Plataforma multimodal Spectralis HRA com módulo de angiografia e OCT. Histórico completo de manutenção pelo fabricante. Excelente para diagnóstico avançado de retina.",
    maintenanceHistory: [
      { date: "Jul 2026", desc: "Revisão de 5 anos com troca de óptica" },
      { date: "Jan 2026", desc: "Calibração de módulo de angiografia" },
      { date: "Jul 2025", desc: "Manutenção preventiva" },
    ],
    contact: { name: "Dr. Henrique Tavares", phone: "(11) 9876-5432", email: "compras@institutovisao.com.br" },
  },
  {
    id: "MK-303",
    type: "equipamento",
    manufacturer: "TOPCON",
    model: "Ultra-Widefield Daytona",
    ageYears: 2,
    examCount: 28740,
    maintenanceStatus: "Em dia",
    condition: "Seminovo",
    price: 320000,
    unit: "Hospital de Olhos Minas",
    location: "Belo Horizonte, MG",
    photo: "https://readdy.ai/api/search-image?query=Ultra%20widefield%20fundus%20camera%20Daytona%20ophthalmic%20imaging%20device%20with%20patient%20headrest%20in%20a%20modern%20ophthalmology%20clinic%20professional%20medical%20equipment%20product%20photo%20clean%20neutral%20background&width=1200&height=800&seq=marketplace-daytona-03&orientation=landscape",
    description:
      "Retinógrafo ultra-widefield Daytona com captura de campo amplo em 200 graus. Baixo tempo de uso, manutenção preventiva em dia.",
    maintenanceHistory: [
      { date: "Jun 2026", desc: "Calibração de foco e alinhamento" },
      { date: "Dez 2025", desc: "Manutenção preventiva" },
    ],
    contact: { name: "Patrimônio HO Minas", phone: "(31) 3333-4444", email: "patrimonio@hominas.com.br" },
  },
  {
    id: "MK-304",
    type: "servico",
    category: "Peças",
    serviceSubcategory: "Peça de reposição",
    manufacturer: "Haag-Streit",
    model: "Lâmpada de fenda BX 900 — óptica",
    ageYears: 0,
    examCount: 0,
    maintenanceStatus: "Novo",
    condition: "Novo",
    price: 4800,
    unit: "Fornecedor Ocular Med",
    location: "Campinas, SP",
    photo: "https://readdy.ai/api/search-image?query=Slit%20lamp%20ophthalmic%20microscope%20optical%20component%20close%20up%20medical%20equipment%20part%20on%20clean%20white%20background%20professional%20product%20photography%20soft%20studio%20lighting&width=1200&height=800&seq=marketplace-part-04&orientation=landscape",
    description: "Óptica original para lâmpada de fenda Haag-Streit BX 900, lacrada, com garantia de fábrica.",
    maintenanceHistory: [],
    contact: { name: "Vendas Ocular Med", phone: "(19) 3232-1010", email: "vendas@ocularmed.com.br" },
  },
  {
    id: "MK-305",
    type: "servico",
    category: "Calibração",
    serviceSubcategory: "Serviço técnico",
    manufacturer: "Multi-fabricante",
    model: "Calibração de OCT e retinógrafos",
    ageYears: 0,
    examCount: 0,
    maintenanceStatus: "Sob demanda",
    condition: "Novo",
    price: 1800,
    unit: "Ocular Engenharia",
    location: "Atendimento nacional",
    photo: "https://readdy.ai/api/search-image?query=Technician%20calibrating%20ophthalmic%20diagnostic%20equipment%20with%20precision%20tools%20in%20a%20clean%20workshop%20professional%20service%20scene%20neutral%20background%20medical%20device%20maintenance&width=1200&height=800&seq=marketplace-service-05&orientation=landscape",
    description: "Serviço de calibração certificada para equipamentos de imagem oftalmológica, com laudo técnico e emissão de certificado.",
    maintenanceHistory: [],
    contact: { name: "Ocular Engenharia", phone: "0800 000 1234", email: "servicos@oculareng.com.br" },
  },
  {
    id: "MK-306",
    type: "servico",
    category: "Instalação",
    serviceSubcategory: "Instalação e treinamento",
    manufacturer: "Multi-fabricante",
    model: "Instalação + treinamento de equipe",
    ageYears: 0,
    examCount: 0,
    maintenanceStatus: "Sob demanda",
    condition: "Novo",
    price: 6500,
    unit: "Ocular Engenharia",
    location: "Atendimento nacional",
    photo: "https://readdy.ai/api/search-image?query=Professional%20trainer%20teaching%20medical%20staff%20to%20operate%20ophthalmic%20equipment%20in%20a%20modern%20clinic%20training%20room%20professional%20service%20scene%20neutral%20background&width=1200&height=800&seq=marketplace-training-06&orientation=landscape",
    description: "Instalação completa de equipamentos oftalmológicos com treinamento presencial da equipe técnica e clínica.",
    maintenanceHistory: [],
    contact: { name: "Ocular Engenharia", phone: "0800 000 1234", email: "servicos@oculareng.com.br" },
  },
];

export interface MarketplaceTransaction {
  id: string;
  listing: string;
  counterparty: string;
  value: number;
  status: "Em negociação" | "Concluída" | "Cancelada";
  date: string;
  direction: "enviada" | "recebida";
}

export const marketplaceTransactions: MarketplaceTransaction[] = [
  { id: "TR-801", listing: "Spectralis HRA — usado", counterparty: "Clínica Retina Paulista", value: 240000, status: "Em negociação", date: "18/08/2026", direction: "enviada" },
  { id: "TR-800", listing: "Calibração de OCT", counterparty: "Ocular Engenharia", value: 1800, status: "Concluída", date: "02/08/2026", direction: "recebida" },
  { id: "TR-799", listing: "DRI-Triton — seminovo", counterparty: "Hospital de Olhos Minas", value: 185000, status: "Em negociação", date: "29/07/2026", direction: "recebida" },
  { id: "TR-798", listing: "Instalação + treinamento", counterparty: "Ocular Engenharia", value: 6500, status: "Cancelada", date: "15/07/2026", direction: "enviada" },
];