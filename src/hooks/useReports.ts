import { useAsyncData } from "@/hooks/useAsyncData";
import { listReports, type ReportListParams } from "@/services/reports.service";

export function useReports(params: ReportListParams = {}) {
  const { status = "Todos", patientId, search = "", page = 0, pageSize = 20 } = params;
  return useAsyncData(
    () => listReports({ status, patientId, search, page, pageSize }),
    [status, patientId, search, page, pageSize]
  );
}