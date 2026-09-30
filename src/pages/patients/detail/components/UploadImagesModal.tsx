import { useRef, useState } from "react";
import { uploadExamImage, isAllowedImage } from "@/services/images.service";
import type { Exam } from "@/types/clinical";

interface UploadImagesModalProps {
  open: boolean;
  patientId: string;
  exams: Exam[];
  defaultExamId?: string;
  onClose: () => void;
  onUploaded: () => void;
}

interface QueueItem {
  id: string;
  file: File;
  status: "pending" | "uploading" | "done" | "error";
  message?: string;
}

const ACCEPT = "image/jpeg,image/jpg,image/png,image/webp";

export default function UploadImagesModal({
  open,
  patientId,
  exams,
  defaultExamId,
  onClose,
  onUploaded,
}: UploadImagesModalProps) {
  const [examId, setExamId] = useState(defaultExamId ?? exams[0]?.id ?? "");
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  if (!open) return null;

  const selectedExam = exams.find((e) => e.id === examId);

  function addFiles(files: FileList | File[]) {
    const next: QueueItem[] = [];
    Array.from(files).forEach((file) => {
      if (!isAllowedImage(file)) {
        next.push({ id: `${file.name}-${Date.now()}-${Math.random()}`, file, status: "error", message: "Formato não suportado (use JPEG, PNG ou WEBP)." });
      } else {
        next.push({ id: `${file.name}-${Date.now()}-${Math.random()}`, file, status: "pending" });
      }
    });
    setQueue((prev) => [...prev, ...next]);
  }

  async function uploadOne(item: QueueItem) {
    if (!selectedExam) return;
    setQueue((prev) => prev.map((q) => (q.id === item.id ? { ...q, status: "uploading", message: undefined } : q)));
    try {
      await uploadExamImage({
        file: item.file,
        patientId,
        examId: selectedExam.id,
        modality: selectedExam.modality,
        eye: selectedExam.eye,
      });
      setQueue((prev) => prev.map((q) => (q.id === item.id ? { ...q, status: "done" } : q)));
    } catch (err) {
      setQueue((prev) =>
        prev.map((q) =>
          q.id === item.id
            ? { ...q, status: "error", message: err instanceof Error ? err.message : "Falha no upload." }
            : q
        )
      );
    }
  }

  async function uploadAll() {
    const pending = queue.filter((q) => q.status === "pending" || q.status === "error");
    // eslint-disable-next-line no-restricted-syntax
    for (const item of pending) {
      // eslint-disable-next-line no-await-in-loop
      await uploadOne(item);
    }
    onUploaded();
  }

  const hasPending = queue.some((q) => q.status === "pending" || q.status === "error");
  const doneCount = queue.filter((q) => q.status === "done").length;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <div className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-lg border border-background-200 bg-background-50 p-6">
        <div className="mb-5 flex items-start justify-between">
          <div>
            <h2 className="text-lg font-bold text-foreground-950">Adicionar imagens</h2>
            <p className="mt-1 text-sm text-foreground-500">
              Envie exames em JPEG, PNG ou WEBP para o exame selecionado.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 items-center justify-center rounded-md text-foreground-500 hover:bg-background-100"
            aria-label="Fechar"
          >
            <i className="ri-close-line text-lg" />
          </button>
        </div>

        <div className="mb-4">
          <label className="mb-1 block text-sm font-medium text-foreground-700">Exame de destino</label>
          <select
            value={examId}
            onChange={(e) => setExamId(e.target.value)}
            className="w-full rounded-md border border-background-200 bg-background-50 px-3 py-2 text-sm text-foreground-900 focus:border-primary-400 focus:outline-none"
          >
            {exams.length === 0 && <option value="">Nenhum exame disponível</option>}
            {exams.map((e) => (
              <option key={e.id} value={e.id}>
                {e.type} — {e.eye ?? "—"} · {e.date ?? ""}
              </option>
            ))}
          </select>
          {exams.length === 0 && (
            <p className="mt-1 text-xs text-rose-600">
              Crie um exame antes de enviar imagens.
            </p>
          )}
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            if (e.dataTransfer.files) addFiles(e.dataTransfer.files);
          }}
          onClick={() => inputRef.current?.click()}
          className={`flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed px-5 py-8 text-center transition-colors ${
            dragging ? "border-primary-400 bg-primary-50" : "border-background-300 bg-background-50 hover:bg-background-100"
          }`}
        >
          <i className="ri-upload-cloud-2-line text-3xl text-foreground-400" />
          <p className="mt-2 text-sm font-medium text-foreground-700">
            Arraste imagens aqui ou clique para selecionar
          </p>
          <p className="mt-0.5 text-xs text-foreground-400">JPEG · PNG · WEBP</p>
          <input
            ref={inputRef}
            type="file"
            accept={ACCEPT}
            multiple
            className="hidden"
            onChange={(e) => {
              if (e.target.files) addFiles(e.target.files);
              e.target.value = "";
            }}
          />
        </div>

        {queue.length > 0 && (
          <ul className="mt-4 space-y-2">
            {queue.map((q) => (
              <li
                key={q.id}
                className="flex items-center gap-3 rounded-md border border-background-200 bg-background-50 px-3 py-2"
              >
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-background-100 text-foreground-500">
                  <i className="ri-image-line" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-foreground-800">{q.file.name}</p>
                  <p className="text-[11px] text-foreground-400">
                    {(q.file.size / 1024).toFixed(0)} KB
                    {q.message ? ` · ${q.message}` : ""}
                  </p>
                </div>
                {q.status === "uploading" && <i className="ri-loader-4-line animate-spin text-primary-600" />}
                {q.status === "done" && <i className="ri-checkbox-circle-line text-emerald-600" />}
                {q.status === "error" && (
                  <button
                    type="button"
                    onClick={() => void uploadOne(q)}
                    className="whitespace-nowrap rounded-md border border-background-200 px-2 py-1 text-xs font-medium text-foreground-600 hover:bg-background-100"
                  >
                    Tentar de novo
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}

        <div className="mt-5 flex items-center justify-between">
          <span className="text-xs text-foreground-500">
            {doneCount > 0 ? `${doneCount} enviada(s)` : ""}
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={onClose}
              className="whitespace-nowrap rounded-md border border-background-200 px-4 py-2 text-sm font-medium text-foreground-600 hover:bg-background-100"
            >
              Fechar
            </button>
            <button
              type="button"
              disabled={!hasPending || exams.length === 0}
              onClick={() => void uploadAll()}
              className="whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600 disabled:opacity-50"
            >
              Enviar imagens
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}