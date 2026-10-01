import type {
  ClinicalWorkspaceSection,
  RetiSyncModeMeta,
  ViewportLayout,
  ViewportSyncAxis,
} from "@/types/imaging";

// ─────────────────────────────────────────────────────────────
// Workspaces clínicos da sidebar esquerda.
// IMPORTANTE: apenas o que realmente existe está como `ready: true`.
// Tudo o que ainda não foi implementado aparece como "Coming soon".
// Nunca fingir que uma análise clínica existe.
// ─────────────────────────────────────────────────────────────

export const CLINICAL_WORKSPACES: ClinicalWorkspaceSection[] = [
  {
    key: "general",
    label: "General",
    icon: "ri-layout-grid-line",
    items: [
      { key: "document-viewer", label: "Document Viewer", icon: "ri-file-text-line", ready: false },
      { key: "imaging-viewer", label: "Imaging Viewer", icon: "ri-image-2-line", ready: true },
      { key: "compare", label: "Compare", icon: "ri-layout-column-line", ready: true },
    ],
  },
  {
    key: "retina",
    label: "Retina",
    icon: "ri-eye-line",
    items: [
      { key: "oct-viewer", label: "OCT Viewer", icon: "ri-scan-2-line", ready: false },
      { key: "macular-analysis", label: "Macular Analysis", icon: "ri-focus-2-line", ready: false },
      { key: "change-analysis", label: "Change Analysis", icon: "ri-line-chart-line", ready: false },
      { key: "raster-scans", label: "Raster Scans", icon: "ri-grid-fill", ready: false },
      { key: "angiography", label: "Angiography", icon: "ri-drop-line", ready: false },
      { key: "retisync", label: "RetiSync", icon: "ri-time-line", ready: false },
    ],
  },
  {
    key: "glaucoma",
    label: "Glaucoma",
    icon: "ri-eye-off-line",
    items: [
      { key: "optic-nerve", label: "Optic Nerve", icon: "ri-eye-line", ready: false },
      { key: "rnfl", label: "RNFL", icon: "ri-stack-line", ready: false },
      { key: "visual-field", label: "Visual Field", icon: "ri-focus-3-line", ready: false },
      { key: "structure-function", label: "Structure × Function", icon: "ri-node-tree", ready: false },
      { key: "progression-g", label: "Progression", icon: "ri-line-chart-line", ready: false },
    ],
  },
  {
    key: "cornea",
    label: "Cornea",
    icon: "ri-landscape-line",
    items: [
      { key: "topography", label: "Topography", icon: "ri-landscape-line", ready: false },
      { key: "tomography", label: "Tomography", icon: "ri-stack-line", ready: false },
      { key: "pachymetry", label: "Pachymetry", icon: "ri-ruler-2-line", ready: false },
      { key: "progression-c", label: "Progression", icon: "ri-line-chart-line", ready: false },
    ],
  },
  {
    key: "anterior",
    label: "Anterior Segment",
    icon: "ri-camera-lens-line",
    items: [
      { key: "biometry", label: "Biometry", icon: "ri-ruler-line", ready: false },
      { key: "anterior-imaging", label: "Anterior Imaging", icon: "ri-camera-lens-line", ready: false },
    ],
  },
  {
    key: "documents",
    label: "Documents",
    icon: "ri-folder-3-line",
    items: [
      { key: "reports", label: "Reports", icon: "ri-file-text-line", ready: true, route: "/reports" },
      { key: "pdfs", label: "PDFs", icon: "ri-file-pdf-2-line", ready: false },
      { key: "attachments", label: "Attachments", icon: "ri-attachment-2", ready: false },
    ],
  },
];

export const COMING_SOON_LABEL = "Coming soon";

// ─────────────────────────────────────────────────────────────
// Layouts de viewport
// ─────────────────────────────────────────────────────────────

export interface ViewerLayoutOption {
  key: ViewportLayout;
  label: string;
  count: number;
  icon: string;
}

export const VIEWER_LAYOUTS: ViewerLayoutOption[] = [
  { key: "1x1", label: "1 × 1", count: 1, icon: "ri-square-line" },
  { key: "1x2", label: "1 × 2", count: 2, icon: "ri-layout-column-line" },
  { key: "2x1", label: "2 × 1", count: 2, icon: "ri-layout-row-line" },
  { key: "2x2", label: "2 × 2", count: 4, icon: "ri-layout-grid-line" },
  { key: "3x1", label: "3 × 1", count: 3, icon: "ri-layout-3-line" },
];

export function layoutViewportCount(layout: ViewportLayout): number {
  return VIEWER_LAYOUTS.find((l) => l.key === layout)?.count ?? 1;
}

export function layoutGridClass(layout: ViewportLayout): string {
  switch (layout) {
    case "1x2":
      return "grid-cols-1 lg:grid-cols-2";
    case "2x1":
      return "grid-cols-1 lg:grid-cols-2 grid-rows-2";
    case "2x2":
      return "grid-cols-1 sm:grid-cols-2";
    case "3x1":
      return "grid-cols-1 md:grid-cols-3";
    default:
      return "grid-cols-1";
  }
}

// ─────────────────────────────────────────────────────────────
// VIEWPORT SYNCHRONIZATION (somente UI nesta sprint)
// Distinto de ANATOMICAL REGISTRATION (responsabilidade futura do RetiSync).
// ─────────────────────────────────────────────────────────────

export interface SyncAxisOption {
  key: ViewportSyncAxis;
  label: string;
  icon: string;
  ready: boolean;
}

export const VIEWPORT_SYNC_AXES: SyncAxisOption[] = [
  { key: "zoom", label: "Zoom", icon: "ri-zoom-in-line", ready: true },
  { key: "pan", label: "Pan", icon: "ri-drag-move-line", ready: true },
  { key: "frame", label: "Frame", icon: "ri-film-line", ready: false },
  { key: "slice", label: "Slice", icon: "ri-stack-line", ready: false },
  { key: "crosshair", label: "Crosshair", icon: "ri-crosshair-2-line", ready: false },
];

export const SYNC_DISCLAIMER =
  "Sincronização de viewport (zoom/pan). Não é registro anatômico — o alinhamento real será responsabilidade do RetiSync.";

// ─────────────────────────────────────────────────────────────
// RetiSync — modos preparados dentro do Compare Workspace
// ─────────────────────────────────────────────────────────────

export const RETISYNC_MODES: RetiSyncModeMeta[] = [
  {
    key: "side-by-side",
    label: "Side by Side",
    icon: "ri-layout-column-line",
    ready: true,
    description: "Estudos lado a lado para leitura comparativa.",
  },
  {
    key: "overlay",
    label: "Overlay",
    icon: "ri-stack-line",
    ready: false,
    description: "Sobreposição de exames (requer alinhamento do RetiSync).",
  },
  {
    key: "flicker",
    label: "Flicker",
    icon: "ri-flashlight-line",
    ready: false,
    description: "Alternância rápida entre exames.",
  },
  {
    key: "difference",
    label: "Difference",
    icon: "ri-contrast-line",
    ready: false,
    description: "Mapa de diferença entre exames.",
  },
  {
    key: "smart-alignment",
    label: "Smart Alignment",
    icon: "ri-magic-line",
    ready: false,
    description: "Alinhamento automático (RetiSync).",
  },
  {
    key: "roi-tracking",
    label: "ROI Tracking",
    icon: "ri-focus-2-line",
    ready: false,
    description: "Acompanhamento de região de interesse (RetiSync).",
  },
];

export const RETISYNC_DISCLAIMER =
  "Registration e alinhamento anatômico serão responsabilidade do RetiSync. Nesta fundação apenas o modo Side by Side está disponível.";

// Ferramentas do viewer: reais vs. preparadas (disabled).
export interface ViewerTool {
  key: string;
  icon: string;
  label: string;
  ready: boolean;
}

export const VIEWER_TOOLS: ViewerTool[] = [
  { key: "pan", icon: "ri-drag-move-line", label: "Pan", ready: true },
  { key: "fit", icon: "ri-fullscreen-line", label: "Ajustar à tela", ready: true },
  { key: "actual", icon: "ri-aspect-ratio-line", label: "1:1", ready: true },
  { key: "brightness", icon: "ri-contrast-2-line", label: "Brilho / Contraste (em breve)", ready: false },
  { key: "measure", icon: "ri-ruler-line", label: "Medição (em breve)", ready: false },
  { key: "annotation", icon: "ri-edit-2-line", label: "Anotação (em breve)", ready: false },
];