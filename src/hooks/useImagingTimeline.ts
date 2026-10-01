import { useAsyncData } from "@/hooks/useAsyncData";
import { listPatientImagingTimeline } from "@/services/imagingTimeline.service";
import type { ImagingTimeline } from "@/types/imaging";

/** Timeline longitudinal de imagem de um paciente (Estudos + Exames reais). */
export function useImagingTimeline(patientId?: string) {
  return useAsyncData<ImagingTimeline>(
    () =>
      patientId
        ? listPatientImagingTimeline(patientId)
        : Promise.resolve({ entries: [], modalities: [], dates: [] }),
    [patientId]
  );
}