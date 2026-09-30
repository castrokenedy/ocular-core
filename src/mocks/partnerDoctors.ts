export interface PartnerDoctor {
  id: string;
  name: string;
  specialty: string;
  crm: string;
  clinic: string;
  city: string;
  referredPatients: number;
  pendingReports: number;
  status: "Ativo" | "Inativo" | "Pendente";
}

export const partnerDoctors: PartnerDoctor[] = [
  { id: "PD-01", name: "Dr. Gabriel Costa de Andrade", specialty: "Oftalmologista Geral", crm: "CRM-SP 145892", clinic: "Clínica Retina Paulista", city: "São Paulo, SP", referredPatients: 214, pendingReports: 2, status: "Ativo" },
  { id: "PD-02", name: "Dra. Fernanda Lima", specialty: "Oftalmologista Geral", crm: "CRM-SP 158903", clinic: "Instituto da Visão Jardins", city: "São Paulo, SP", referredPatients: 147, pendingReports: 1, status: "Ativo" },
  { id: "PD-03", name: "Dr. Marcos Vinícius Rocha", specialty: "Endocrinologista", crm: "CRM-SP 132455", clinic: "Centro Médico Diabetes & Cia", city: "Campinas, SP", referredPatients: 89, pendingReports: 0, status: "Ativo" },
  { id: "PD-04", name: "Dra. Patrícia Nogueira", specialty: "Clínico Geral", crm: "CRM-RJ 98712", clinic: "Clínica Saúde Plena", city: "Rio de Janeiro, RJ", referredPatients: 56, pendingReports: 0, status: "Ativo" },
  { id: "PD-05", name: "Dr. Henrique Tavares", specialty: "Oftalmologista Geral", crm: "CRM-MG 74521", clinic: "Hospital de Olhos Minas", city: "Belo Horizonte, MG", referredPatients: 31, pendingReports: 0, status: "Pendente" },
];