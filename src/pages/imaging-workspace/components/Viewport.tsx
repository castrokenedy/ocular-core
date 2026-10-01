import { useCallback, useEffect, useRef, useState } from "react";
import { useDerivativeUrl } from "@/hooks/useDerivativeUrl";
import { formatDateTimePtBr } from "@/lib/clinicalIds";
import { lateralityShort, modalityMeta } from "@/lib/imagingModalities";
import type { ViewerLoadState, ViewportDataset } from "@/types/imaging";

interface ViewportProps {
  dataset: ViewportDataset | null;
  zoom: number;
  activeTools: string[];
  loadState: ViewerLoadState;
  synced: boolean;
  onZoomChange: (zoom: number) => void;
}

const STATE_MESSAGE: Record<Exclude<ViewerLoadState, "READY">, { icon: string; title: string; hint: string }> = {
  EMPTY: {
    icon: "ri-image-line",
    title: "Nenhuma imagem selecionada",
    hint: "Selecione uma data/modalidade na timeline e um estudo no navegador.",
  },
  LOADING: { icon: "ri-loader-4-line", title: "Carregando imagem…", hint: "" },
  PROCESSING: {
    icon: "ri-loader-4-line",
    title: "Processando",
    hint: "Aguardando o Imaging Processing Worker gerar thumbnails/preview (WebP).",
  },
  ERROR: {
    icon: "ri-error-warning-line",
    title: "Falha ao carregar",
    hint: "Não foi possível exibir esta imagem.",
  },
  UNSUPPORTED: {
    icon: "ri-file-unknow-line",
    title: "Visualização ainda não disponível para este formato",
    hint: "O DICOM original permanece armazenado; não há derivado renderizável nesta versão.",
  },
};

/**
 * Viewport individual.
 * §16/§21 — usa o PREVIEW (WebP) via signed URL do Viewer API; o DICOM original
 * nunca é usado como imagem. Pan/zoom reais; brilho/contraste, medição e
 * anotação ainda não existem (disabled na toolbar).
 */
export default function Viewport({
  dataset,
  zoom,
  activeTools,
  loadState,
  synced,
  onZoomChange,
}: ViewportProps) {
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const [imgState, setImgState] = useState<"loading" | "ready" | "error">("loading");
  const dragStart = useRef({ x: 0, y: 0 });
  const panStart = useRef({ x: 0, y: 0 });
  const renewRef = useRef(false);

  const key = `${dataset?.studyId ?? "none"}:${dataset?.seriesId ?? ""}:${dataset?.instanceId ?? ""}`;

  // §16/§18 — PREVIEW via derivative (signed URL sob demanda).
  const derivativeId = dataset?.previewDerivativeId ?? null;
  const needsDerivative = Boolean(dataset && !dataset.url && derivativeId);
  const derivative = useDerivativeUrl(needsDerivative ? derivativeId : null, needsDerivative);
  const imageUrl = dataset?.url ?? derivative.url ?? null;

  useEffect(() => {
    setPan({ x: 0, y: 0 });
    setImgState(imageUrl ? "loading" : "ready");
    renewRef.current = false;
  }, [key, imageUrl]);

  useEffect(() => {
    if (zoom <= 1) setPan({ x: 0, y: 0 });
  }, [zoom]);

  const panEnabled = activeTools.includes("pan") || zoom > 1;

  const onMouseDown = useCallback(
    (e: React.MouseEvent) => {
      if (!panEnabled || !imageUrl) return;
      setDragging(true);
      dragStart.current = { x: e.clientX, y: e.clientY };
      panStart.current = { ...pan };
    },
    [panEnabled, pan, imageUrl]
  );

  const onMouseMove = useCallback(
    (e: React.MouseEvent) => {
      if (!dragging) return;
      setPan({
        x: panStart.current.x + (e.clientX - dragStart.current.x),
        y: panStart.current.y + (e.clientY - dragStart.current.y),
      });
    },
    [dragging]
  );

  const onWheel = useCallback(
    (e: React.WheelEvent) => {
      if (!imageUrl) return;
      e.preventDefault();
      const next = Math.min(6, Math.max(0.25, zoom + (e.deltaY > 0 ? -0.2 : 0.2)));
      onZoomChange(+next.toFixed(2));
    },
    [imageUrl, zoom, onZoomChange]
  );

  // §19 — renovação controlada: no máximo uma tentativa por imagem.
  const handleImgError = () => {
    if (needsDerivative && !renewRef.current) {
      renewRef.current = true;
      derivative.renew();
      return;
    }
    setImgState("error");
  };

  let effective: ViewerLoadState;
  if (imageUrl) {
    effective = imgState === "error" ? "ERROR" : imgState === "loading" ? "LOADING" : "READY";
  } else if (loadState === "READY") {
    effective = derivative.error ? "ERROR" : "LOADING";
  } else {
    effective = loadState;
  }

  const meta = dataset ? modalityMeta(dataset.modality) : null;
  const showWarning =
    dataset?.processingStatus === "WARNING" || dataset?.classification === "DOCUMENT";
  const frameManifest = dataset?.frameManifest ?? null;
  const isMultiframe = Boolean(frameManifest && frameManifest.frameCount > 1);
  const repIndex = frameManifest?.representativeFrameIndex ?? null;

  return (
    <div className="flex h-full min-h-0 flex-col overflow-hidden rounded-md border border-foreground-800/70 bg-foreground-950">
      {/* Viewport header */}
      <div className="flex items-center gap-2 border-b border-foreground-800/70 px-2.5 py-1.5">
        <span className="flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wide text-foreground-300">
          {meta && <i className={`${meta.icon} text-foreground-400`} />}
          {meta?.short ?? "—"}
        </span>
        {dataset?.laterality && (
          <span className="rounded-full bg-foreground-800 px-1.5 py-0.5 text-[9px] font-bold text-foreground-100">
            {lateralityShort(dataset.laterality)}
          </span>
        )}
        <span className="truncate text-[10px] text-foreground-400">
          {dataset?.performedAt ? formatDateTimePtBr(dataset.performedAt) : "—"}
        </span>
        {showWarning && (
          <span
            className="flex items-center gap-1 rounded-full bg-amber-500/20 px-1.5 py-0.5 text-[9px] font-semibold text-amber-300"
            title="Derivado disponível com ressalva técnica (não é interpretação clínica)."
          >
            <i className="ri-alert-line" /> ressalva técnica
          </span>
        )}
        {synced && (
          <span className="ml-auto flex items-center gap-1 text-[9px] font-medium text-accent-300" title="Viewport sincronizado (UI)">
            <i className="ri-link" /> Sync
          </span>
        )}
      </div>

      {/* Canvas */}
      <div
        className={`relative flex flex-1 items-center justify-center overflow-hidden ${
          panEnabled && imageUrl ? (dragging ? "cursor-grabbing" : "cursor-grab") : "cursor-default"
        }`}
        onMouseDown={onMouseDown}
        onMouseMove={onMouseMove}
        onMouseUp={() => setDragging(false)}
        onMouseLeave={() => setDragging(false)}
        onWheel={onWheel}
      >
        {effective !== "READY" && (
          <div className="flex flex-col items-center gap-1.5 px-4 text-center text-foreground-400">
            <i
              className={`${STATE_MESSAGE[effective].icon} text-3xl ${
                effective === "LOADING" || effective === "PROCESSING" ? "animate-spin" : ""
              }`}
            />
            <p className="text-xs font-medium text-foreground-200">{STATE_MESSAGE[effective].title}</p>
            {STATE_MESSAGE[effective].hint && (
              <p className="max-w-xs text-[10px] text-foreground-500">{STATE_MESSAGE[effective].hint}</p>
            )}
          </div>
        )}

        {imageUrl && (
          <img
            src={imageUrl}
            alt={`${meta?.label ?? "Imagem"} ${dataset?.laterality ?? ""}`}
            draggable={false}
            onLoad={() => setImgState("ready")}
            onError={handleImgError}
            className={`max-h-full max-w-full select-none object-contain transition-opacity duration-200 ${
              effective === "READY" ? "opacity-100" : "opacity-0"
            }`}
            style={{
              transform: `scale(${zoom}) translate(${pan.x / zoom}px, ${pan.y / zoom}px)`,
              transformOrigin: "center center",
            }}
          />
        )}
      </div>

      {/* Footer */}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5 border-t border-foreground-800/70 px-2.5 py-1 text-[9px] text-foreground-500">
        <span>{Math.round(zoom * 100)}%</span>
        {dataset?.instanceNumber != null && <span>Inst. {dataset.instanceNumber}</span>}
        {isMultiframe && (
          <span
            className="flex items-center gap-1 text-foreground-400"
            title={frameManifest?.strategyNote ?? "Frame representativo técnico"}
          >
            <i className="ri-film-line" />
            Frame representativo{repIndex != null ? ` (${repIndex + 1}/${frameManifest?.frameCount})` : ""}
          </span>
        )}
        {dataset?.deviceName && <span className="truncate">{dataset.deviceName}</span>}
      </div>
    </div>
  );
}