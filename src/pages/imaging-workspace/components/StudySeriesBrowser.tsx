import { useEffect, useState } from "react";
import Badge from "@/components/base/Badge";
import DerivativeThumb from "./DerivativeThumb";
import { formatDatePtBr } from "@/lib/clinicalIds";
import { imagingStatusMeta, imagingSourceLabel } from "@/lib/imagingStatus";
import { lateralityShort, modalityMeta, normalizeModality, parseLaterality } from "@/lib/imagingModalities";
import type { StudyWithSeries } from "@/types/imaging";

interface StudySeriesBrowserProps {
  groups: StudyWithSeries[];
  loading: boolean;
  error: string | null;
  onReload: () => void;
  deviceName: (deviceId: string | null) => string;
  selectedStudyId: string | null;
  onSelectStudy: (studyId: string) => void;
  onOpenInViewer: (studyId: string, seriesId: string, instanceId: string | null) => void;
  compareMode: boolean;
  compareSelection: string[];
  onToggleCompareStudy: (studyId: string) => void;
  // Sprint 04E-B — carregamento preguiçoso via Viewer API (§14/§37)
  onExpandStudy?: (studyId: string) => void;
  onExpandSeries?: (seriesId: string) => void;
  seriesLoading?: Record<string, boolean>;
  instancesLoading?: Record<string, boolean>;
}

interface SeriesBlockProps {
  group: StudyWithSeries;
  entry: StudyWithSeries["series"][number];
  onOpenInViewer: (studyId: string, seriesId: string, instanceId: string | null) => void;
  onExpandSeries?: (seriesId: string) => void;
  instancesLoading?: Record<string, boolean>;
}

/** Série + instâncias. Pede as instâncias do Viewer API só quando renderizada (§14). */
function SeriesBlock({
  group,
  entry,
  onOpenInViewer,
  onExpandSeries,
  instancesLoading,
}: SeriesBlockProps) {
  const { series: s, instances } = entry;
  const seriesId = s.id;

  useEffect(() => {
    onExpandSeries?.(seriesId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [seriesId]);

  const loadingInstances = Boolean(instancesLoading?.[seriesId]);
  const instanceCount = s.instance_count ?? instances.length;

  return (
    <div className="border-b border-background-100 px-3 py-2 last:border-b-0">
      <div className="mb-1.5 flex items-center gap-2">
        <i className="ri-stack-line text-xs text-foreground-400" />
        <span className="text-[11px] font-semibold text-foreground-800">
          Série {s.series_number ?? "—"}
        </span>
        <span className="truncate text-[10px] text-foreground-500">
          {s.series_description ?? s.modality ?? "—"}
        </span>
        {s.laterality && (
          <span className="rounded-full bg-secondary-100 px-1.5 py-0.5 text-[9px] font-semibold text-secondary-800">
            {lateralityShort(parseLaterality(s.laterality))}
          </span>
        )}
        <span className="ml-auto text-[10px] text-foreground-400">{instanceCount} inst.</span>
      </div>

      {loadingInstances && instances.length === 0 ? (
        <div className="flex gap-1.5 pl-5">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-14 w-14 shrink-0 animate-pulse rounded border border-background-100 bg-background-100" />
          ))}
        </div>
      ) : instances.length === 0 ? (
        <p className="pl-5 text-[10px] text-foreground-400">Sem instâncias.</p>
      ) : (
        <div className="flex gap-1.5 overflow-x-auto pl-5 pb-0.5">
          {instances.slice(0, 24).map((inst) => {
            const label = `Instância ${inst.instanceNumber ?? "—"} · ${inst.filename}`;
            return (
              <button
                key={inst.id}
                type="button"
                onClick={() => onOpenInViewer(group.study.id, seriesId, inst.id)}
                title={label}
                className="group relative h-14 w-14 shrink-0 overflow-hidden rounded border border-background-200 bg-background-100 transition-colors hover:border-primary-400"
              >
                <DerivativeThumb
                  derivativeId={inst.thumbnailDerivativeId ?? null}
                  fallbackUrl={inst.thumbnailUrl ?? inst.previewUrl ?? null}
                  alt={label}
                  className="h-full w-full"
                />
                <span className="absolute bottom-0 left-0 right-0 bg-foreground-950/60 text-center text-[8px] text-background-50">
                  {inst.instanceNumber ?? "—"}
                </span>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

/**
 * Study Browser → Series Browser → Instances.
 * Exibe apenas informação existente; quando não há derivado, mostra um
 * placeholder técnico elegante (nunca imagem médica falsa).
 */
export default function StudySeriesBrowser({
  groups,
  loading,
  error,
  onReload,
  deviceName,
  selectedStudyId,
  onSelectStudy,
  onOpenInViewer,
  compareMode,
  compareSelection,
  onToggleCompareStudy,
  onExpandStudy,
  onExpandSeries,
  seriesLoading,
  instancesLoading,
}: StudySeriesBrowserProps) {
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  if (loading) {
    return (
      <div className="space-y-2 p-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="h-16 animate-pulse rounded-md bg-background-100" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col items-center gap-2 px-4 py-10 text-center">
        <i className="ri-error-warning-line text-2xl text-foreground-400" />
        <p className="text-xs text-foreground-600">{error}</p>
        <button
          type="button"
          onClick={onReload}
          className="whitespace-nowrap rounded-md bg-primary-500 px-3 py-1.5 text-xs font-semibold text-background-50 hover:bg-primary-600"
        >
          Tentar novamente
        </button>
      </div>
    );
  }

  if (groups.length === 0) {
    return (
      <div className="flex flex-col items-center gap-2 px-4 py-12 text-center">
        <i className="ri-folder-open-line text-3xl text-foreground-300" />
        <p className="text-xs font-medium text-foreground-600">
          Nenhum estudo para a seleção atual.
        </p>
        <p className="text-[11px] text-foreground-400">
          Selecione uma data/modalidade na timeline ao lado.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-2 p-2.5">
      {groups.map((group) => {
        const { study } = group;
        const meta = imagingStatusMeta(study.status);
        const modality = normalizeModality(study.modality) ?? normalizeModality(study.study_description);
        const modMeta = modalityMeta(modality);
        const seriesCount = study.series_count ?? group.series.length;
        const instanceCount =
          study.instance_count ?? group.series.reduce((acc, s) => acc + s.instances.length, 0);
        const selected = selectedStudyId === study.id;
        const inCompare = compareSelection.includes(study.id);
        const open = expanded[study.id] ?? selected;
        const loadingSeries = Boolean(seriesLoading?.[study.id]);

        const lateralityValues = Array.from(
          new Set(
            group.series
              .map((s) => s.series.laterality)
              .filter((v): v is string => Boolean(v))
          )
        );

        return (
          <div
            key={study.id}
            className={`overflow-hidden rounded-md border transition-colors ${
              selected ? "border-primary-300 bg-primary-50/40" : "border-background-200 bg-background-50"
            }`}
          >
            <div className="flex items-start gap-2 px-2.5 py-2">
              <button
                type="button"
                onClick={() => {
                  onSelectStudy(study.id);
                  onExpandStudy?.(study.id);
                  setExpanded((prev) => ({ ...prev, [study.id]: !open }));
                }}
                className="flex h-6 w-6 shrink-0 items-center justify-center rounded text-foreground-400 hover:bg-background-100"
                aria-expanded={open}
                title="Expandir estudo"
              >
                <i className={`ri-arrow-right-s-line transition-transform ${open ? "rotate-90" : ""}`} />
              </button>

              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-background-100 text-foreground-500">
                <i className={`${modMeta.icon} text-base`} />
              </span>

              <button
                type="button"
                onClick={() => {
                  onSelectStudy(study.id);
                  onExpandStudy?.(study.id);
                }}
                className="min-w-0 flex-1 text-left"
              >
                <div className="flex items-center gap-1.5">
                  <span className="truncate text-xs font-semibold text-foreground-900">
                    {study.study_description ?? modMeta.label}
                  </span>
                  <Badge tone={meta.tone} dot>
                    {meta.label}
                  </Badge>
                </div>
                <div className="mt-0.5 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[10px] text-foreground-500">
                  <span>
                    <i className="ri-calendar-line mr-0.5" />
                    {study.study_date ? formatDatePtBr(study.study_date) : "Data não informada"}
                  </span>
                  <span className="flex items-center gap-0.5">
                    <i className="ri-eye-line" />
                    {lateralityValues.length > 0 ? lateralityValues.join(" / ") : "Lateralidade n/i"}
                  </span>
                  <span className="flex items-center gap-0.5">
                    <i className="ri-stack-line" />
                    {seriesCount} série{seriesCount === 1 ? "" : "s"} · {instanceCount} inst.
                  </span>
                  {study.source_api === "python"
                    ? study.devices && study.devices.length > 0 && (
                        <span className="flex items-center gap-0.5">
                          <i className="ri-cpu-line" />
                          {study.devices
                            .map((d) => [d.manufacturer, d.model].filter(Boolean).join(" "))
                            .filter(Boolean)
                            .join(" / ")}
                        </span>
                      )
                    : study.device_id && (
                        <span className="flex items-center gap-0.5">
                          <i className="ri-cpu-line" />
                          {deviceName(study.device_id)}
                        </span>
                      )}
                  {study.source_api !== "python" && (
                    <span className="flex items-center gap-0.5">
                      <i className="ri-inbox-archive-line" />
                      {imagingSourceLabel(study.source)}
                    </span>
                  )}
                </div>
              </button>

              <div className="flex shrink-0 flex-col items-end gap-1">
                {compareMode && (
                  <button
                    type="button"
                    onClick={() => onToggleCompareStudy(study.id)}
                    title="Adicionar/remover da comparação"
                    className={`flex h-6 w-6 items-center justify-center rounded-md border text-[11px] ${
                      inCompare
                        ? "border-accent-400 bg-accent-500 text-background-50"
                        : "border-background-300 text-foreground-400 hover:border-accent-400"
                    }`}
                  >
                    <i className={inCompare ? "ri-check-line" : "ri-add-line"} />
                  </button>
                )}
                {group.series[0] && (
                  <button
                    type="button"
                    onClick={() => onOpenInViewer(study.id, group.series[0].series.id, null)}
                    className="flex h-6 items-center gap-1 whitespace-nowrap rounded-md border border-background-200 px-2 text-[10px] font-medium text-foreground-600 hover:bg-background-100 hover:text-primary-600"
                  >
                    <i className="ri-focus-3-line" /> Viewer
                  </button>
                )}
              </div>
            </div>

            {open && (
              <div className="border-t border-background-100 bg-background-50">
                {loadingSeries && group.series.length === 0 ? (
                  <div className="space-y-2 px-3 py-2">
                    {Array.from({ length: 2 }).map((_, i) => (
                      <div key={i} className="h-8 animate-pulse rounded bg-background-100" />
                    ))}
                  </div>
                ) : group.series.length === 0 ? (
                  <p className="px-3 py-2.5 text-[11px] text-foreground-400">
                    Estudo sem séries registradas.
                  </p>
                ) : (
                  group.series.map((s) => (
                    <SeriesBlock
                      key={s.series.id}
                      group={group}
                      entry={s}
                      onOpenInViewer={onOpenInViewer}
                      onExpandSeries={onExpandSeries}
                      instancesLoading={instancesLoading}
                    />
                  ))
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}