import { useCallback, useEffect, useState } from "react";
import {
  isAbortError,
  isOcularApiError,
  ocularApiErrorMessage,
  ocularGatewayConfigured,
} from "@/services/ocularApi.client";
import { getImagingPatientSummary } from "@/services/ocularViewerApi.service";
import type { ApiPatientSummary } from "@/types/viewerApi";

export type PatientSummaryStatus = "idle" | "loading" | "success" | "error";

export interface ImagingPatientSummaryState {
  status: PatientSummaryStatus;
  data: ApiPatientSummary | null;
  /** Status HTTP real do Gateway (401/403/404/5xx); 0 = rede; null = sem erro. */
  errorStatus: number | null;
  error: string | null;
  configured: boolean;
  reload: () => void;
}

/**
 * Imaging Workspace → Gateway → PostgreSQL OCULAR.
 *
 * Fonte única de existência, acesso e identificação (nome/MRN/nascimento/sexo) do
 * paciente nesta rota. NÃO usa o Supabase/Readdy (`usePatient`), que continua
 * servindo apenas ao Patient Workspace legado.
 */
export function useImagingPatientSummary(patientId?: string): ImagingPatientSummaryState {
  const configured = ocularGatewayConfigured();
  const [status, setStatus] = useState<PatientSummaryStatus>("idle");
  const [data, setData] = useState<ApiPatientSummary | null>(null);
  const [errorStatus, setErrorStatus] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    if (!configured || !patientId) {
      setStatus("idle");
      setData(null);
      setErrorStatus(null);
      setError(null);
      return;
    }
    const controller = new AbortController();
    setStatus("loading");
    setErrorStatus(null);
    setError(null);
    getImagingPatientSummary(patientId, { signal: controller.signal })
      .then((summary) => {
        if (controller.signal.aborted) return;
        setData(summary);
        setStatus("success");
      })
      .catch((err) => {
        if (isAbortError(err) || controller.signal.aborted) return;
        setData(null);
        setErrorStatus(isOcularApiError(err) ? err.status : null);
        setError(ocularApiErrorMessage(err, "Não foi possível carregar o paciente."));
        setStatus("error");
      });
    return () => controller.abort();
  }, [configured, patientId, nonce]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);

  return { status, data, errorStatus, error, configured, reload };
}
