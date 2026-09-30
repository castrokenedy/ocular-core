export type DeviceStatus = "Conectado" | "Offline" | "Aviso" | "Manutenção" | "Desconhecido";

export interface Device {
  id: string;
  manufacturer: string;
  model: string;
  serial: string;
  unit: string;
  room: string;
  status: DeviceStatus;
  lastCommunication: string;
  integration: string;
  maintenance: string;
}

export const devices: Device[] = [
  { id: "DV-01", manufacturer: "TOPCON", model: "DRI-Triton", serial: "CIR-88231", unit: "Retina Institute", room: "Sala 2", status: "Conectado", lastCommunication: "há 2 min", integration: "DICOM", maintenance: "Ago 2026" },
  { id: "DV-02", manufacturer: "TOPCON", model: "Ultra-Widefield Daytona", serial: "CLA-41027", unit: "Retina Institute", room: "Sala 2", status: "Conectado", lastCommunication: "há 5 min", integration: "DICOM", maintenance: "Set 2026" },
  { id: "DV-03", manufacturer: "TOPCON", model: "3D OCT-1 Maestro2", serial: "TOC-77314", unit: "Retina Institute", room: "Sala 1", status: "Aviso", lastCommunication: "há 18 min", integration: "Conector Ocular", maintenance: "Ago 2026" },
  { id: "DV-04", manufacturer: "HEIDELBERG", model: "Spectralis HRA", serial: "SPC-11908", unit: "Retina Institute", room: "Sala 3", status: "Conectado", lastCommunication: "há 3 min", integration: "DICOM", maintenance: "Out 2026" },
  { id: "DV-05", manufacturer: "Haag-Streit", model: "Octopus 900", serial: "OCT-55213", unit: "Retina Institute", room: "Sala 4", status: "Offline", lastCommunication: "há 3 h", integration: "Importação Manual", maintenance: "Jul 2026" },
  { id: "DV-06", manufacturer: "NIDEK", model: "RS-330", serial: "NDK-90126", unit: "Retina Institute", room: "Sala 1", status: "Manutenção", lastCommunication: "há 1 dia", integration: "Importação de Pasta", maintenance: "Em andamento" },
];