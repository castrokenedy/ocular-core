import { useState } from "react";
import { Link } from "react-router-dom";
import PageHeader from "@/components/feature/PageHeader";
import Card from "@/components/base/Card";
import { useAsyncData } from "@/hooks/useAsyncData";
import { usePatients } from "@/hooks/usePatients";
import { listImages, withSignedUrls } from "@/services/images.service";
import { formatDatePtBr } from "@/lib/clinicalIds";

const MODALITIES = ["Todas", "OCT", "Retinografia", "Campo Visual", "Angiografia", "Biometria", "Topografia", "Paquimetria", "Outro"];
const EYES = ["Todos", "OD", "OS", "OU", "NA"];
const PAGE_SIZE = 24;

export default function ImagesGallery() {
  const [patientId, setPatientId] = useState<string>("");
  const [modality, setModality] = useState("Todas");
  const [eye, setEye] = useState("Todos");
  const [page, setPage] = useState(0);
  const [search, setSearch] = useState("");

  const patientsState = usePatients({ search, status: "Todas", page: 0, pageSize: 50 });
  const patients = patientsState.data?.items ?? [];
  const selectedPatient = patients.find((p) => p.id === patientId);

  const imagesState = useAsyncData(
    () =>
      listImages({ patientId: patientId || undefined, modality, eye, page, pageSize: PAGE_SIZE }).then(
        async (r) => ({ ...r, items: await withSignedUrls(r.items) })
      ),
    [patientId, modality, eye, page]
  );

  const images = imagesState.data?.items ?? [];
  const total = imagesState.data?.count ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="mx-auto max-w-[1400px]">
      <PageHeader
        crumbs={[{ label: "Clínico" }, { label: "Imagens" }]}
        title="Galeria de Imagens"
        subtitle={selectedPatient ? `${selectedPatient.name}` : "Todos os pacientes"}
      />

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[280px_1fr]">
        {/* Filtro por paciente */}
        <Card className="h-fit">
          <div className="border-b border-background-200 p-3">
            <div className="relative">
              <i className="ri-search-line absolute left-3 top-1/2 -translate-y-1/2 text-sm text-foreground-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Buscar paciente…"
                className="w-full rounded-md border border-background-200 bg-background-50 py-2 pl-9 pr-3 text-sm text-foreground-900 placeholder:text-foreground-400 focus:border-primary-400 focus:outline-none"
              />
            </div>
          </div>
          <ul className="max-h-[60vh] overflow-y-auto">
            <li>
              <button
                type="button"
                onClick={() => {
                  setPatientId("");
                  setPage(0);
                }}
                className={`w-full px-4 py-2.5 text-left text-sm transition-colors ${
                  patientId === "" ? "bg-primary-50 font-medium text-primary-700" : "text-foreground-700 hover:bg-background-100"
                }`}
              >
                Todos os pacientes
              </button>
            </li>
            {patientsState.loading ? (
              <li className="px-4 py-3 text-xs text-foreground-400">Carregando…</li>
            ) : (
              patients.map((p) => (
                <li key={p.id}>
                  <button
                    type="button"
                    onClick={() => {
                      setPatientId(p.id);
                      setPage(0);
                    }}
                    className={`flex w-full flex-col px-4 py-2.5 text-left transition-colors ${
                      patientId === p.id ? "bg-primary-50 text-primary-700" : "text-foreground-700 hover:bg-background-100"
                    }`}
                  >
                    <span className="truncate text-sm font-medium">{p.name}</span>
                    <span className="truncate font-mono text-[11px] text-foreground-400">
                      {p.medical_record_number || p.id}
                    </span>
                  </button>
                </li>
              ))
            )}
          </ul>
        </Card>

        {/* Galeria */}
        <Card>
          <div className="flex flex-col gap-3 border-b border-background-200 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
            <h3 className="text-sm font-semibold text-foreground-950">Imagens</h3>
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={modality}
                onChange={(e) => {
                  setModality(e.target.value);
                  setPage(0);
                }}
                className="rounded-md border border-background-200 bg-background-50 px-3 py-1.5 text-sm text-foreground-700 focus:outline-none"
              >
                {MODALITIES.map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
              <select
                value={eye}
                onChange={(e) => {
                  setEye(e.target.value);
                  setPage(0);
                }}
                className="rounded-md border border-background-200 bg-background-50 px-3 py-1.5 text-sm text-foreground-700 focus:outline-none"
              >
                {EYES.map((e) => (
                  <option key={e}>{e}</option>
                ))}
              </select>
            </div>
          </div>

          {imagesState.loading ? (
            <div className="grid grid-cols-2 gap-4 p-5 sm:grid-cols-3 lg:grid-cols-4">
              {Array.from({ length: 8 }).map((_, i) => (
                <div key={i} className="aspect-[4/3] animate-pulse rounded-lg bg-background-100" />
              ))}
            </div>
          ) : imagesState.error ? (
            <div className="flex flex-col items-center justify-center px-5 py-16 text-center">
              <i className="ri-error-warning-line mb-3 text-3xl text-foreground-400" />
              <p className="text-sm text-foreground-600">{imagesState.error}</p>
              <button
                type="button"
                onClick={imagesState.reload}
                className="mt-4 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
              >
                Tentar novamente
              </button>
            </div>
          ) : images.length === 0 ? (
            <div className="flex flex-col items-center justify-center px-5 py-16 text-center">
              <i className="ri-image-2-line mb-3 text-3xl text-foreground-300" />
              <p className="text-sm text-foreground-600">Nenhuma imagem encontrada.</p>
              <p className="mt-1 text-xs text-foreground-400">
                As imagens são enviadas dentro do exame, no prontuário do paciente.
              </p>
            </div>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-4 p-5 sm:grid-cols-3 lg:grid-cols-4">
                {images.map((img) => (
                  <Link
                    key={img.id}
                    to={`/viewer?patientId=${img.patient_id ?? ""}&examId=${img.exam_id}&imageId=${img.id}`}
                    className="group overflow-hidden rounded-lg border border-background-200 bg-background-50 transition-colors hover:border-primary-300"
                  >
                    <div className="relative aspect-[4/3] w-full overflow-hidden bg-background-100">
                      {img.url ? (
                        <img
                          src={img.url}
                          alt={img.filename}
                          title={img.filename}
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
                      <p className="truncate text-sm font-medium text-foreground-900">{img.filename}</p>
                      <p className="mt-0.5 text-xs text-foreground-500">
                        {img.eye ?? "—"} · {formatDatePtBr(img.created_at)}
                      </p>
                    </div>
                  </Link>
                ))}
              </div>
              <div className="flex items-center justify-between border-t border-background-200 px-5 py-3">
                <span className="text-xs text-foreground-500">
                  Página {page + 1} de {totalPages} · {total} imagem{total === 1 ? "" : "s"}
                </span>
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    disabled={page === 0}
                    onClick={() => setPage((p) => Math.max(0, p - 1))}
                    className="flex h-8 w-8 items-center justify-center rounded-md border border-background-200 text-foreground-500 hover:bg-background-100 disabled:opacity-40"
                  >
                    <i className="ri-arrow-left-s-line" />
                  </button>
                  <button
                    type="button"
                    disabled={page >= totalPages - 1}
                    onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                    className="flex h-8 w-8 items-center justify-center rounded-md border border-background-200 text-foreground-500 hover:bg-background-100 disabled:opacity-40"
                  >
                    <i className="ri-arrow-right-s-line" />
                  </button>
                </div>
              </div>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}