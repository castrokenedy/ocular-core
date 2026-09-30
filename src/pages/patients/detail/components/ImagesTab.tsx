import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import Card from "@/components/base/Card";
import { formatDatePtBr } from "@/lib/clinicalIds";
import type { Exam, ExamImage } from "@/types/clinical";

interface ImagesTabProps {
  patientId: string;
  images: ExamImage[];
  exams: Exam[];
  loading: boolean;
  error: string | null;
  onUpload: () => void;
}

export default function ImagesTab({ patientId, images, exams, loading, error, onUpload }: ImagesTabProps) {
  const [modality, setModality] = useState("Todas");
  const [eye, setEye] = useState("Todos");

  const modalities = useMemo(
    () => ["Todas", ...Array.from(new Set(images.map((i) => i.modality).filter(Boolean) as string[]))],
    [images]
  );
  const eyes = ["Todos", "OD", "OS", "OU", "NA"];

  const filtered = useMemo(
    () =>
      images.filter(
        (i) =>
          (modality === "Todas" || i.modality === modality) &&
          (eye === "Todos" || i.eye === eye)
      ),
    [images, modality, eye]
  );

  const examMap = useMemo(() => {
    const map = new Map<string, Exam>();
    exams.forEach((e) => map.set(e.id, e));
    return map;
  }, [exams]);

  return (
    <Card>
      <div className="flex flex-col gap-3 border-b border-background-200 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
        <h3 className="text-sm font-semibold text-foreground-950">Galeria de Imagens</h3>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={modality}
            onChange={(e) => setModality(e.target.value)}
            className="rounded-md border border-background-200 bg-background-50 px-3 py-1.5 text-sm text-foreground-700 focus:outline-none"
          >
            {modalities.map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
          <select
            value={eye}
            onChange={(e) => setEye(e.target.value)}
            className="rounded-md border border-background-200 bg-background-50 px-3 py-1.5 text-sm text-foreground-700 focus:outline-none"
          >
            {eyes.map((e) => (
              <option key={e}>{e}</option>
            ))}
          </select>
          <button
            type="button"
            onClick={onUpload}
            disabled={exams.length === 0}
            className="whitespace-nowrap rounded-md bg-primary-500 px-3 py-1.5 text-xs font-semibold text-background-50 hover:bg-primary-600 disabled:opacity-50"
          >
            <i className="ri-image-add-line mr-1" /> Adicionar imagens
          </button>
        </div>
      </div>

      {loading ? (
        <div className="grid grid-cols-2 gap-4 p-5 sm:grid-cols-3 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="aspect-[4/3] animate-pulse rounded-lg bg-background-100" />
          ))}
        </div>
      ) : error ? (
        <div className="flex flex-col items-center justify-center px-5 py-16 text-center">
          <i className="ri-error-warning-line mb-3 text-3xl text-foreground-400" />
          <p className="text-sm text-foreground-600">{error}</p>
        </div>
      ) : filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center px-5 py-16 text-center">
          <i className="ri-image-2-line mb-3 text-3xl text-foreground-300" />
          <p className="text-sm text-foreground-600">Nenhuma imagem disponível.</p>
          {exams.length > 0 ? (
            <button
              type="button"
              onClick={onUpload}
              className="mt-4 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
            >
              <i className="ri-image-add-line mr-1.5" /> Adicionar imagens
            </button>
          ) : (
            <p className="mt-2 text-xs text-foreground-400">Crie um exame antes de adicionar imagens.</p>
          )}
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-4 p-5 sm:grid-cols-3 lg:grid-cols-4">
            {filtered.map((img) => {
              const exam = examMap.get(img.exam_id);
              const to = `/viewer?patientId=${patientId}&examId=${img.exam_id}&imageId=${img.id}`;
              return (
                <Link
                  key={img.id}
                  to={to}
                  className="group overflow-hidden rounded-lg border border-background-200 bg-background-50 transition-colors hover:border-primary-300"
                >
                  <div className="relative aspect-[4/3] w-full overflow-hidden bg-background-100">
                    {img.url ? (
                      <img
                        src={img.url}
                        alt={`${exam?.type ?? "Imagem"} ${img.eye ?? ""}`}
                        title={`${exam?.type ?? "Imagem"} — ${img.eye ?? ""}`}
                        className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                      />
                    ) : (
                      <div className="flex h-full w-full items-center justify-center text-foreground-300">
                        <i className="ri-image-line text-2xl" />
                      </div>
                    )}
                    {img.modality && (
                      <span className="absolute left-2 top-2 rounded bg-foreground-950/60 px-1.5 py-0.5 text-[10px] font-semibold text-background-50">
                        {img.modality}
                      </span>
                    )}
                  </div>
                  <div className="p-3">
                    <p className="truncate text-sm font-medium text-foreground-900">
                      {exam?.type ?? img.filename}
                    </p>
                    <p className="mt-0.5 text-xs text-foreground-500">
                      {img.eye ?? "—"} · {formatDatePtBr(img.created_at)}
                    </p>
                  </div>
                </Link>
              );
            })}
          </div>
          <div className="border-t border-background-200 px-5 py-3 text-xs text-foreground-500">
            Exibindo {filtered.length} de {images.length} imagens
          </div>
        </>
      )}
    </Card>
  );
}