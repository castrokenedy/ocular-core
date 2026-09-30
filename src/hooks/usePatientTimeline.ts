import { useAsyncData } from "@/hooks/useAsyncData";
import { listTimelineByPatient } from "@/services/timeline.service";
import type { TimelineEvent } from "@/types/clinical";

export function usePatientTimeline(patientId?: string) {
  return useAsyncData<TimelineEvent[]>(
    () => (patientId ? listTimelineByPatient(patientId) : Promise.resolve([])),
    [patientId]
  );
}