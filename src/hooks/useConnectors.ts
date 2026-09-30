import { useAsyncData } from "@/hooks/useAsyncData";
import { listConnectors, listCredentials } from "@/services/connectors.service";
import { listIngestionSessions } from "@/services/ingestion.service";
import { listProcessingJobs } from "@/services/processingJobs.service";
import { listEvents } from "@/services/eventLog.service";

export function useConnectors() {
  return useAsyncData(listConnectors, []);
}

export function useConnectorCredentials(connectorId: string | null, nonce = 0) {
  return useAsyncData(
    () => (connectorId ? listCredentials(connectorId) : Promise.resolve([])),
    [connectorId, nonce]
  );
}

export function useIngestionSessions(nonce = 0) {
  return useAsyncData(() => listIngestionSessions(50), [nonce]);
}

export function useProcessingJobs(nonce = 0) {
  return useAsyncData(() => listProcessingJobs(50), [nonce]);
}

export function useEventLog(nonce = 0) {
  return useAsyncData(() => listEvents(50), [nonce]);
}