import { useAsyncData } from "@/hooks/useAsyncData";
import { listExamsByPatient } from "@/services/exams.service";
import type { Exam } from "@/types/clinical";

export function usePatientExams(patientId?: string) {
  return useAsyncData<Exam[]>(
    () => (patientId ? listExamsByPatient(patientId) : Promise.resolve([])),
    [patientId]
  );
}