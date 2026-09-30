import { useAsyncData } from "@/hooks/useAsyncData";
import { loadWorkQueue } from "@/services/workQueue.service";

export function useWorkQueue() {
  return useAsyncData(() => loadWorkQueue(), []);
}