import { useAsyncData } from "@/hooks/useAsyncData";
import { listPatients, type PatientListParams } from "@/services/patients.service";

export function usePatients(params: PatientListParams = {}) {
  const { search = "", status = "Todas", page = 0, pageSize = 20 } = params;
  return useAsyncData(
    () => listPatients({ search, status, page, pageSize }),
    [search, status, page, pageSize]
  );
}