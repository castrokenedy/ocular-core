export interface Patient {
  id: string;
  name: string;
  dob: string;
  sex: "F" | "M";
  lastExam: string;
  examCount: number;
  status: "Ativo" | "Retorno" | "Novo";
}

export const patients: Patient[] = [
  { id: "PT-2087", name: "Maria Oliveira", dob: "1958-04-12", sex: "F", lastExam: "21/08/2026", examCount: 42, status: "Ativo" },
  { id: "PT-2086", name: "João Silva", dob: "1963-09-28", sex: "M", lastExam: "20/08/2026", examCount: 31, status: "Retorno" },
  { id: "PT-2085", name: "Ana Costa", dob: "1971-01-15", sex: "F", lastExam: "19/08/2026", examCount: 18, status: "Ativo" },
  { id: "PT-2084", name: "Carlos Ferreira", dob: "1955-07-03", sex: "M", lastExam: "18/08/2026", examCount: 57, status: "Ativo" },
  { id: "PT-2083", name: "Beatriz Lima", dob: "1982-11-22", sex: "F", lastExam: "17/08/2026", examCount: 9, status: "Retorno" },
  { id: "PT-2082", name: "Ricardo Santos", dob: "1949-02-08", sex: "M", lastExam: "16/08/2026", examCount: 73, status: "Ativo" },
  { id: "PT-2081", name: "Fernanda Alves", dob: "1968-05-30", sex: "F", lastExam: "15/08/2026", examCount: 26, status: "Ativo" },
  { id: "PT-2080", name: "Paulo Mendes", dob: "1990-12-11", sex: "M", lastExam: "14/08/2026", examCount: 4, status: "Novo" },
  { id: "PT-2079", name: "Juliana Rocha", dob: "1976-06-19", sex: "F", lastExam: "13/08/2026", examCount: 22, status: "Ativo" },
  { id: "PT-2078", name: "Marcos Pereira", dob: "1960-03-25", sex: "M", lastExam: "12/08/2026", examCount: 38, status: "Retorno" },
];