import { useCallback } from "react";
import { usePatientImaging } from "@/hooks/useImaging";
import { useImagingTimeline } from "@/hooks/useImagingTimeline";
import { useOcularImaging } from "@/hooks/useOcularImaging";
import { ocularGatewayConfigured } from "@/services/ocularApi.client";
import type { ImagingWorkspaceSource } from "@/types/imaging";

const NOOP = () => {};

/**
 * Fonte LEGADA — Readdy Backend (estudos/séries/instâncias + imagens locais).
 * Mantida intacta: outras telas do produto ainda dependem dela (§7/§39).
 */
export function useReaddyImaging(patientId?: string): ImagingWorkspaceSource {
  const imaging = usePatientImaging(patientId);
  const timeline = useImagingTimeline(patientId);

  const reload = useCallback(() => {
    imaging.reload();
    timeline.reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [imaging.reload, timeline.reload]);

  return {
    groups: imaging.data?.studies ?? [],
    legacy: imaging.data?.legacy ?? [],
    timeline: timeline.data ?? { entries: [], modalities: [], dates: [] },
    loading: imaging.loading || timeline.loading,
    error: imaging.error ?? timeline.error,
    errorStatus: null,
    reload,
    source: "readdy",
    configured: false,
    hasMoreTimeline: false,
    loadMoreTimeline: NOOP,
    loadingMoreTimeline: false,
    loadSeries: NOOP,
    loadInstances: NOOP,
    seriesLoading: {},
    instancesLoading: {},
  };
}

/**
 * Fonte de dados do Clinical Imaging Workspace.
 * §6/§29 — o transporte é escolhido aqui, uma única vez: Viewer API Python quando
 * `VITE_PUBLIC_GATEWAY_URL` está configurado; senão, Readdy Backend (legado).
 *
 * IMPORTANTE (§29): quando o Python ESTÁ configurado, NÃO caímos para o Readdy em
 * caso de erro. Um erro do Viewer API (403/404/503/rede) é exibido como erro real —
 * o fallback jamais mascara a falha do Python fazendo parecer que a integração funcionou.
 * Os componentes consomem apenas a interface — trocar de transporte não exige
 * reescrever o Viewer.
 */
export function useImagingSource(patientId?: string): ImagingWorkspaceSource {
  const configured = ocularGatewayConfigured();
  const python = useOcularImaging(configured ? patientId : undefined);
  const readdy = useReaddyImaging(configured ? undefined : patientId);
  return configured ? python : readdy;
}