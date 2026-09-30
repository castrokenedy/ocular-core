import { useAsyncData } from "@/hooks/useAsyncData";
import {
  getStudy,
  listInstances,
  listSeries,
  listStudies,
  listStudiesByPatient,
  listUnmatchedStudies,
  loadExamImaging,
  loadPatientImaging,
  getViewerImages,
  type StudyListParams,
} from "@/services/imaging.service";
import type { ExamImaging, ImagingStudy, ViewerImage } from "@/types/imaging";

export function useImagingStudy(studyId?: string) {
  return useAsyncData<ImagingStudy | null>(
    () => (studyId ? getStudy(studyId) : Promise.resolve(null)),
    [studyId]
  );
}

export function useImagingStudies(params: StudyListParams = {}) {
  const { status = "all", patientId, examId, modality, search, page = 0, pageSize = 20 } = params;
  return useAsyncData(
    () => listStudies({ status, patientId, examId, modality, search, page, pageSize }),
    [JSON.stringify(status), patientId, examId, modality, search, page, pageSize]
  );
}

export function usePatientStudies(patientId?: string) {
  return useAsyncData<ImagingStudy[]>(
    () => (patientId ? listStudiesByPatient(patientId) : Promise.resolve([])),
    [patientId]
  );
}

export function useUnmatchedStudies() {
  return useAsyncData<ImagingStudy[]>(() => listUnmatchedStudies(), []);
}

export function useStudySeries(studyId?: string) {
  return useAsyncData(
    () => (studyId ? listSeries(studyId) : Promise.resolve([])),
    [studyId]
  );
}

export function useSeriesInstances(seriesId?: string) {
  return useAsyncData(
    () => (seriesId ? listInstances(seriesId) : Promise.resolve([])),
    [seriesId]
  );
}

/** Modelo unificado (studies + legacy) para um exame. */
export function useExamImaging(examId?: string) {
  return useAsyncData<ExamImaging>(
    () => (examId ? loadExamImaging(examId) : Promise.resolve({ studies: [], legacy: [] })),
    [examId]
  );
}

export function usePatientImaging(patientId?: string) {
  return useAsyncData<ExamImaging>(
    () => (patientId ? loadPatientImaging(patientId) : Promise.resolve({ studies: [], legacy: [] })),
    [patientId]
  );
}

export function useViewerImages(params: { examId?: string; patientId?: string } = {}) {
  const { examId, patientId } = params;
  return useAsyncData<ViewerImage[]>(
    () => getViewerImages({ examId, patientId }),
    [examId, patientId]
  );
}