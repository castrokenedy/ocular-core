import { useAsyncData } from "@/hooks/useAsyncData";
import { listImagesByExam, listImagesByPatient, withSignedUrls } from "@/services/images.service";
import type { ExamImage } from "@/types/clinical";

export function useExamImages(examId?: string) {
  return useAsyncData<ExamImage[]>(
    () => (examId ? listImagesByExam(examId).then(withSignedUrls) : Promise.resolve([])),
    [examId]
  );
}

export function usePatientImages(patientId?: string) {
  return useAsyncData<ExamImage[]>(
    () => (patientId ? listImagesByPatient(patientId).then(withSignedUrls) : Promise.resolve([])),
    [patientId]
  );
}