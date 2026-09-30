import { useEffect, useRef, useState, useCallback } from "react";

interface ImageCanvasProps {
  src: string;
  alt: string;
  zoom: number;
  activeTools: string[];
  onPick?: () => void;
}

export default function ImageCanvas({ src, alt, zoom, activeTools, onPick }: ImageCanvasProps) {
  const [loading, setLoading] = useState(true);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const dragStart = useRef({ x: 0, y: 0 });
  const panStart = useRef({ x: 0, y: 0 });

  useEffect(() => {
    setLoading(true);
    const img = new Image();
    img.src = src;
    img.onload = () => setLoading(false);
    img.onerror = () => setLoading(false);
    return () => {
      img.onload = null;
      img.onerror = null;
    };
  }, [src]);

  const panEnabled = activeTools.includes("pan") || (zoom > 1);

  const onMouseDown = useCallback(
    (e: React.MouseEvent) => {
      if (!panEnabled) return;
      setDragging(true);
      dragStart.current = { x: e.clientX, y: e.clientY };
      panStart.current = { ...pan };
    },
    [panEnabled, pan]
  );

  const onMouseMove = useCallback(
    (e: React.MouseEvent) => {
      if (!dragging) return;
      const dx = e.clientX - dragStart.current.x;
      const dy = e.clientY - dragStart.current.y;
      setPan({ x: panStart.current.x + dx, y: panStart.current.y + dy });
    },
    [dragging]
  );

  const onMouseUp = useCallback(() => {
    setDragging(false);
  }, []);

  // Reset pan when zoom resets to 1
  useEffect(() => {
    if (zoom <= 1) setPan({ x: 0, y: 0 });
  }, [zoom]);

  return (
    <div
      ref={containerRef}
      className={`relative flex h-full w-full items-center justify-center overflow-hidden ${
        panEnabled ? (dragging ? "cursor-grabbing" : "cursor-grab") : "cursor-default"
      }`}
      onMouseDown={onMouseDown}
      onMouseMove={onMouseMove}
      onMouseUp={onMouseUp}
      onMouseLeave={onMouseUp}
    >
      {loading && (
        <div className="absolute inset-0 z-10 flex flex-col items-center justify-center gap-2 text-foreground-300">
          <i className="ri-loader-4-line animate-spin text-3xl" />
          <span className="text-xs">Carregando imagem em alta resolução…</span>
        </div>
      )}
      <img
        src={src}
        alt={alt}
        onClick={onPick}
        className={`max-h-full max-w-full rounded-md object-contain transition-opacity duration-300 ${
          loading ? "opacity-0" : "opacity-100"
        }`}
        style={{
          transform: `scale(${zoom}) translate(${pan.x / zoom}px, ${pan.y / zoom}px)`,
          transformOrigin: "center center",
        }}
        draggable={false}
      />
    </div>
  );
}