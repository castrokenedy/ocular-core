import { octMacula, octRnfl, fundusRight, fundusLeft, visualField, angiography } from "./images";

export interface GalleryItem {
  id: string;
  src: string;
  label: string;
  modality: string;
  eye: string;
  date: string;
  exam: string;
}

export const gallery: GalleryItem[] = [
  { id: "G-01", src: octMacula, label: "Varredura de mácula", modality: "OCT", eye: "OD", date: "21/08/2026", exam: "EX-5012" },
  { id: "G-02", src: octRnfl, label: "Perfil CFNR", modality: "OCT", eye: "OU", date: "12/06/2026", exam: "EX-5011" },
  { id: "G-03", src: fundusRight, label: "Retinografia colorida", modality: "Retinografia", eye: "OD", date: "12/06/2026", exam: "EX-5010" },
  { id: "G-04", src: fundusLeft, label: "Retinografia colorida", modality: "Retinografia", eye: "OS", date: "02/02/2026", exam: "EX-5009" },
  { id: "G-05", src: visualField, label: "Campimetria", modality: "Campo Visual", eye: "OU", date: "02/02/2026", exam: "EX-5008" },
  { id: "G-06", src: angiography, label: "Fase tardia da AGF", modality: "Angiografia", eye: "OD", date: "30/09/2025", exam: "EX-5007" },
  { id: "G-07", src: octMacula, label: "Varredura de mácula", modality: "OCT", eye: "OS", date: "30/09/2025", exam: "EX-5007" },
  { id: "G-08", src: fundusRight, label: "Retinografia colorida", modality: "Retinografia", eye: "OD", date: "08/03/2024", exam: "EX-4999" },
];