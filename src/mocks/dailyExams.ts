export interface DailyExam {
  id: string;
  patientId: string;
  type: string;
  modality: string;
  device: string;
  eye: "OD" | "OS" | "B" | "OU";
  date: string;
  time: string;
  thumbnail: string;
  fullImage: string;
  reportUrl?: string;
}

/* === Imagens de exame (thumbnails) === */
const imgRedFreeOD = "https://readdy.ai/api/search-image?query=Grayscale%20red-free%20filtered%20fundus%20photograph%20of%20human%20right%20eye%20retina%20centered%20on%20optic%20disc%20and%20macula%20with%20branching%20retinal%20vessels%20high%20contrast%20dark%20background%20clinical%20ophthalmic%20diagnostic%20imaging%20professional%20quality&width=400&height=300&seq=redfree-od-01&orientation=landscape";
const imgRedFreeOS = "https://readdy.ai/api/search-image?query=Grayscale%20red-free%20filtered%20fundus%20photograph%20of%20human%20left%20eye%20retina%20centered%20on%20optic%20disc%20and%20macula%20with%20branching%20retinal%20vessels%20high%20contrast%20dark%20background%20clinical%20ophthalmic%20diagnostic%20imaging%20professional%20quality&width=400&height=300&seq=redfree-os-01&orientation=landscape";
const imgRetinoOD = "https://readdy.ai/api/search-image?query=High%20resolution%20color%20fundus%20photograph%20of%20right%20eye%20retina%20showing%20optic%20disc%20macula%20and%20branching%20blood%20vessels%20warm%20orange%20red%20tissue%20tones%20crisp%20clinical%20ophthalmic%20diagnostic%20photography%20dark%20circular%20vignette%20framing&width=400&height=300&seq=retino-od-01&orientation=landscape";
const imgRetinoOS = "https://readdy.ai/api/search-image?query=High%20resolution%20color%20fundus%20photograph%20of%20left%20eye%20retina%20showing%20optic%20disc%20macula%20and%20branching%20blood%20vessels%20warm%20orange%20red%20tissue%20tones%20crisp%20clinical%20ophthalmic%20diagnostic%20photography%20dark%20circular%20vignette%20framing&width=400&height=300&seq=retino-os-01&orientation=landscape";
const imgCOMC = "https://readdy.ai/api/search-image?query=Computerized%20corneal%20topography%20color%20map%20showing%20corneal%20curvature%20with%20radial%20color%20gradient%20warm%20red%20cool%20blue%20green%20zones%20clinical%20ophthalmic%20diagnostic%20report%20layout%20white%20background%20professional%20medical%20imaging&width=400&height=300&seq=comc-01&orientation=landscape";
const imgTopoOD = "https://readdy.ai/api/search-image?query=Corneal%20topography%20color-coded%20elevation%20map%20of%20right%20eye%20with%20warm%20red%20cool%20blue%20green%20radial%20gradient%20zones%20clinical%20ophthalmic%20diagnostic%20report%20white%20background%20professional%20medical%20imaging&width=400&height=300&seq=topo-od-01&orientation=landscape";
const imgTopoOS = "https://readdy.ai/api/search-image?query=Corneal%20topography%20color-coded%20elevation%20map%20of%20left%20eye%20with%20warm%20red%20cool%20blue%20green%20radial%20gradient%20zones%20clinical%20ophthalmic%20diagnostic%20report%20white%20background%20professional%20medical%20imaging&width=400&height=300&seq=topo-os-01&orientation=landscape";
const imgOCTMacOD = "https://readdy.ai/api/search-image?query=Cross-sectional%20optical%20coherence%20tomography%20scan%20of%20right%20eye%20macula%20showing%20layered%20retinal%20tissue%20foveal%20depression%20grayscale%20with%20subtle%20teal%20false%20color%20high%20resolution%20clinical%20ophthalmic%20diagnostic%20imaging%20dark%20background&width=400&height=300&seq=oct-mac-od-01&orientation=landscape";
const imgOCTMacOS = "https://readdy.ai/api/search-image?query=Cross-sectional%20optical%20coherence%20tomography%20scan%20of%20left%20eye%20macula%20showing%20layered%20retinal%20tissue%20foveal%20depression%20grayscale%20with%20subtle%20teal%20false%20color%20high%20resolution%20clinical%20ophthalmic%20diagnostic%20imaging%20dark%20background&width=400&height=300&seq=oct-mac-os-01&orientation=landscape";
const imgCampoVisual = "https://readdy.ai/api/search-image?query=Visual%20field%20perimetry%20test%20result%20showing%20grayscale%20sensitivity%20map%20with%20numerical%20threshold%20values%20clinical%20ophthalmic%20diagnostic%20chart%20clean%20white%20background%20professional%20medical%20report%20layout&width=400&height=300&seq=campo-01&orientation=landscape";
const imgAngioOD = "https://readdy.ai/api/search-image?query=Fluorescein%20angiography%20image%20of%20right%20eye%20retina%20showing%20retinal%20vascular%20circulation%20with%20bright%20fluorescent%20dye%20highlighting%20vessels%20dark%20background%20high%20contrast%20clinical%20ophthalmic%20diagnostic%20imaging&width=400&height=300&seq=angio-od-01&orientation=landscape";
const imgAngioOS = "https://readdy.ai/api/search-image?query=Fluorescein%20angiography%20image%20of%20left%20eye%20retina%20showing%20retinal%20vascular%20circulation%20with%20bright%20fluorescent%20dye%20highlighting%20vessels%20dark%20background%20high%20contrast%20clinical%20ophthalmic%20diagnostic%20imaging&width=400&height=300&seq=angio-os-01&orientation=landscape";

/* === Imagens em alta resolução (viewer) === */
const imgRedFreeODFull = "https://readdy.ai/api/search-image?query=Grayscale%20red-free%20filtered%20fundus%20photograph%20of%20human%20right%20eye%20retina%20centered%20on%20optic%20disc%20and%20macula%20with%20branching%20retinal%20vessels%20high%20contrast%20dark%20background%20clinical%20ophthalmic%20diagnostic%20imaging%20professional%20quality&width=1400&height=1050&seq=redfree-od-full-01&orientation=landscape";
const imgRedFreeOSFull = "https://readdy.ai/api/search-image?query=Grayscale%20red-free%20filtered%20fundus%20photograph%20of%20human%20left%20eye%20retina%20centered%20on%20optic%20disc%20and%20macula%20with%20branching%20retinal%20vessels%20high%20contrast%20dark%20background%20clinical%20ophthalmic%20diagnostic%20imaging%20professional%20quality&width=1400&height=1050&seq=redfree-os-full-01&orientation=landscape";
const imgRetinoODFull = "https://readdy.ai/api/search-image?query=High%20resolution%20color%20fundus%20photograph%20of%20right%20eye%20retina%20showing%20optic%20disc%20macula%20and%20branching%20blood%20vessels%20warm%20orange%20red%20tissue%20tones%20crisp%20clinical%20ophthalmic%20diagnostic%20photography%20dark%20circular%20vignette%20framing&width=1400&height=1050&seq=retino-od-full-01&orientation=landscape";
const imgRetinoOSFull = "https://readdy.ai/api/search-image?query=High%20resolution%20color%20fundus%20photograph%20of%20left%20eye%20retina%20showing%20optic%20disc%20macula%20and%20branching%20blood%20vessels%20warm%20orange%20red%20tissue%20tones%20crisp%20clinical%20ophthalmic%20diagnostic%20photography%20dark%20circular%20vignette%20framing&width=1400&height=1050&seq=retino-os-full-01&orientation=landscape";
const imgCOMCFull = "https://readdy.ai/api/search-image?query=Computerized%20corneal%20topography%20color%20map%20showing%20corneal%20curvature%20with%20radial%20color%20gradient%20warm%20red%20cool%20blue%20green%20zones%20clinical%20ophthalmic%20diagnostic%20report%20layout%20white%20background%20professional%20medical%20imaging&width=1400&height=1050&seq=comc-full-01&orientation=landscape";
const imgTopoODFull = "https://readdy.ai/api/search-image?query=Corneal%20topography%20color-coded%20elevation%20map%20of%20right%20eye%20with%20warm%20red%20cool%20blue%20green%20radial%20gradient%20zones%20clinical%20ophthalmic%20diagnostic%20report%20white%20background%20professional%20medical%20imaging&width=1400&height=1050&seq=topo-od-full-01&orientation=landscape";
const imgTopoOSFull = "https://readdy.ai/api/search-image?query=Corneal%20topography%20color-coded%20elevation%20map%20of%20left%20eye%20with%20warm%20red%20cool%20blue%20green%20radial%20gradient%20zones%20clinical%20ophthalmic%20diagnostic%20report%20white%20background%20professional%20medical%20imaging&width=1400&height=1050&seq=topo-os-full-01&orientation=landscape";
const imgOCTMacODFull = "https://readdy.ai/api/search-image?query=Cross-sectional%20optical%20coherence%20tomography%20scan%20of%20right%20eye%20macula%20showing%20layered%20retinal%20tissue%20foveal%20depression%20grayscale%20with%20subtle%20teal%20false%20color%20high%20resolution%20clinical%20ophthalmic%20diagnostic%20imaging%20dark%20background&width=1400&height=1050&seq=oct-mac-od-full-01&orientation=landscape";
const imgOCTMacOSFull = "https://readdy.ai/api/search-image?query=Cross-sectional%20optical%20coherence%20tomography%20scan%20of%20left%20eye%20macula%20showing%20layered%20retinal%20tissue%20foveal%20depression%20grayscale%20with%20subtle%20teal%20false%20color%20high%20resolution%20clinical%20ophthalmic%20diagnostic%20imaging%20dark%20background&width=1400&height=1050&seq=oct-mac-os-full-01&orientation=landscape";
const imgCampoVisualFull = "https://readdy.ai/api/search-image?query=Visual%20field%20perimetry%20test%20result%20showing%20grayscale%20sensitivity%20map%20with%20numerical%20threshold%20values%20clinical%20ophthalmic%20diagnostic%20chart%20clean%20white%20background%20professional%20medical%20report%20layout&width=1400&height=1050&seq=campo-full-01&orientation=landscape";
const imgAngioODFull = "https://readdy.ai/api/search-image?query=Fluorescein%20angiography%20image%20of%20right%20eye%20retina%20showing%20retinal%20vascular%20circulation%20with%20bright%20fluorescent%20dye%20highlighting%20vessels%20dark%20background%20high%20contrast%20clinical%20ophthalmic%20diagnostic%20imaging&width=1400&height=1050&seq=angio-od-full-01&orientation=landscape";
const imgAngioOSFull = "https://readdy.ai/api/search-image?query=Fluorescein%20angiography%20image%20of%20left%20eye%20retina%20showing%20retinal%20vascular%20circulation%20with%20bright%20fluorescent%20dye%20highlighting%20vessels%20dark%20background%20high%20contrast%20clinical%20ophthalmic%20diagnostic%20imaging&width=1400&height=1050&seq=angio-os-full-01&orientation=landscape";

export const dailyExams: DailyExam[] = [
  /* === Sessão 21/08/2026 — Camilly Vitória Folha (PT-256312) === */
  { id: "EX-CAM-01", patientId: "256312", type: "Red-Free", modality: "Retinografia", device: "Ultra-Widefield Califórnia", eye: "OD", date: "21/08/2026", time: "08:23:38", thumbnail: imgRedFreeOD, fullImage: imgRedFreeODFull },
  { id: "EX-CAM-02", patientId: "256312", type: "Red-Free", modality: "Retinografia", device: "Ultra-Widefield Califórnia", eye: "OS", date: "21/08/2026", time: "08:23:38", thumbnail: imgRedFreeOS, fullImage: imgRedFreeOSFull },
  { id: "EX-CAM-03", patientId: "256312", type: "Retinografia", modality: "Retinografia", device: "Ultra-Widefield Califórnia", eye: "OD", date: "21/08/2026", time: "08:24:15", thumbnail: imgRetinoOD, fullImage: imgRetinoODFull },
  { id: "EX-CAM-04", patientId: "256312", type: "Retinografia", modality: "Retinografia", device: "Ultra-Widefield Califórnia", eye: "OS", date: "21/08/2026", time: "08:24:15", thumbnail: imgRetinoOS, fullImage: imgRetinoOSFull },
  { id: "EX-CAM-05", patientId: "256312", type: "COMC", modality: "Topografia", device: "Visionix VX650", eye: "B", date: "21/08/2026", time: "09:15:22", thumbnail: imgCOMC, fullImage: imgCOMCFull },
  { id: "EX-CAM-06", patientId: "256312", type: "Topografia", modality: "Topografia", device: "Visionix VX650", eye: "B", date: "21/08/2026", time: "09:16:05", thumbnail: imgTopoOD, fullImage: imgTopoODFull },

  /* === Sessão 21/08/2026 — Bruno Vinius Rodrigues de Matos (PT-262036) === */
  { id: "EX-BRU-01", patientId: "262036", type: "COMC", modality: "Topografia", device: "Visionix VX650", eye: "B", date: "21/08/2026", time: "08:28:16", thumbnail: imgCOMC, fullImage: imgCOMCFull },

  /* === Sessão 21/08/2026 — Adalberto Penati (PT-21082026) === */
  { id: "EX-ADA-01", patientId: "21082026", type: "OCT Mácula", modality: "OCT", device: "ZEISS CIRRUS 6000", eye: "OD", date: "21/08/2026", time: "10:05:33", thumbnail: imgOCTMacOD, fullImage: imgOCTMacODFull },
  { id: "EX-ADA-02", patientId: "21082026", type: "OCT Mácula", modality: "OCT", device: "ZEISS CIRRUS 6000", eye: "OS", date: "21/08/2026", time: "10:06:12", thumbnail: imgOCTMacOS, fullImage: imgOCTMacOSFull },
  { id: "EX-ADA-03", patientId: "21082026", type: "Retinografia", modality: "Retinografia", device: "TOPCON Daytona", eye: "OD", date: "21/08/2026", time: "10:12:44", thumbnail: imgRetinoOD, fullImage: imgRetinoODFull },

  /* === Sessão 21/08/2026 — Adriana Pereira Evangelista (PT-244490) === */
  { id: "EX-ADR-01", patientId: "244490", type: "Angiofluoresceinografia", modality: "Angiografia", device: "HEIDELBERG Spectralis HRA", eye: "OD", date: "21/08/2026", time: "11:20:05", thumbnail: imgAngioOD, fullImage: imgAngioODFull },
  { id: "EX-ADR-02", patientId: "244490", type: "Angiofluoresceinografia", modality: "Angiografia", device: "HEIDELBERG Spectralis HRA", eye: "OS", date: "21/08/2026", time: "11:21:18", thumbnail: imgAngioOS, fullImage: imgAngioOSFull },

  /* === Sessão 21/08/2026 — Alcides de Oliveira Pinto Junior (PT-260237) === */
  { id: "EX-ALC-01", patientId: "260237", type: "Campo Visual", modality: "Campo Visual", device: "Haag-Streit Octopus 900", eye: "OU", date: "21/08/2026", time: "14:30:00", thumbnail: imgCampoVisual, fullImage: imgCampoVisualFull },
  { id: "EX-ALC-02", patientId: "260237", type: "OCT CFNR", modality: "OCT", device: "TOPCON DRI-Triton", eye: "OU", date: "21/08/2026", time: "14:45:22", thumbnail: imgOCTMacOD, fullImage: imgOCTMacODFull },

  /* === Sessão 17/03/2026 — Camilly Vitória Folha (histórico anterior) === */
  { id: "EX-CAM-H01", patientId: "256312", type: "Red-Free", modality: "Retinografia", device: "Ultra-Widefield Califórnia", eye: "OD", date: "17/03/2026", time: "09:10:15", thumbnail: imgRedFreeOD, fullImage: imgRedFreeODFull },
  { id: "EX-CAM-H02", patientId: "256312", type: "Red-Free", modality: "Retinografia", device: "Ultra-Widefield Califórnia", eye: "OS", date: "17/03/2026", time: "09:10:15", thumbnail: imgRedFreeOS, fullImage: imgRedFreeOSFull },
  { id: "EX-CAM-H03", patientId: "256312", type: "Retinografia", modality: "Retinografia", device: "Ultra-Widefield Califórnia", eye: "OD", date: "17/03/2026", time: "09:11:02", thumbnail: imgRetinoOD, fullImage: imgRetinoODFull },
  { id: "EX-CAM-H04", patientId: "256312", type: "Retinografia", modality: "Retinografia", device: "Ultra-Widefield Califórnia", eye: "OS", date: "17/03/2026", time: "09:11:02", thumbnail: imgRetinoOS, fullImage: imgRetinoOSFull },
  { id: "EX-CAM-H05", patientId: "256312", type: "COMC", modality: "Topografia", device: "Visionix VX650", eye: "B", date: "17/03/2026", time: "10:05:30", thumbnail: imgCOMC, fullImage: imgCOMCFull },
  { id: "EX-CAM-H06", patientId: "256312", type: "Topografia", modality: "Topografia", device: "Visionix VX650", eye: "B", date: "17/03/2026", time: "10:06:18", thumbnail: imgTopoOS, fullImage: imgTopoOSFull },
];

/** Agrupa exames por (patientId, date, device) — sessão de atendimento */
export function groupDailyExamsBySession(exams: DailyExam[]) {
  const groups = new Map<string, DailyExam[]>();
  for (const ex of exams) {
    const key = `${ex.patientId}__${ex.date}__${ex.device}`;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key)!.push(ex);
  }
  return Array.from(groups.entries()).map(([key, items]) => ({
    key,
    patientId: items[0].patientId,
    date: items[0].date,
    device: items[0].device,
    exams: items,
  }));
}

/** Agrupa exames por (patientId, date) — visita do paciente */
export function groupDailyExamsByVisit(exams: DailyExam[]) {
  const groups = new Map<string, DailyExam[]>();
  for (const ex of exams) {
    const key = `${ex.patientId}__${ex.date}`;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key)!.push(ex);
  }
  return Array.from(groups.entries()).map(([key, items]) => ({
    key,
    patientId: items[0].patientId,
    date: items[0].date,
    exams: items,
  }));
}