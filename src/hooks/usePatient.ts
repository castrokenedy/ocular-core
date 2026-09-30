import { useAsyncData } from "@/hooks/useAsyncData";
import { getPatient } from "@/services/patients.service";
import type { Patient } from "@/types/clinical";

export function usePatient(id?: string) {
  return useAsyncData<Patient | null>(
    () => (id ? getPatient(id) : Promise.resolve(null)),
    [id]
  );
}