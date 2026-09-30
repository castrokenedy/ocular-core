// Wrappers tipados da Connector API (machine-to-machine).
// Usados pelo Simulador do Connector — o admin nunca autentica sozinho; ele
// apenas repassa o token ao Gateway, que valida server-side.

import { connectorCall } from "@/lib/gateway";
import type {
  CompleteIngestionSessionResponse,
  ConnectorIdentity,
  CreateIngestionRequest,
  CreateIngestionResponse,
  GetIngestionSessionResponse,
  HeartbeatRequest,
  HeartbeatResponse,
} from "@/types/gateway";

/** Identifica/valida um token (equivalente a um "whoami" do connector). */
export function identifyConnector(token: string): Promise<ConnectorIdentity> {
  return connectorCall<ConnectorIdentity>({
    token,
    path: "/api/v1/connectors/me",
    method: "GET",
  });
}

export function sendHeartbeat(
  token: string,
  payload: HeartbeatRequest
): Promise<HeartbeatResponse> {
  return connectorCall<HeartbeatResponse>({
    token,
    path: "/api/v1/connectors/heartbeat",
    body: payload,
  });
}

export function createIngestionSession(
  token: string,
  idempotencyKey: string,
  payload: CreateIngestionRequest
): Promise<CreateIngestionResponse> {
  return connectorCall<CreateIngestionResponse>({
    token,
    path: "/api/v1/ingestion/sessions",
    idempotencyKey,
    body: payload,
  });
}

export function getIngestionSession(
  token: string,
  sessionId: string
): Promise<GetIngestionSessionResponse> {
  return connectorCall<GetIngestionSessionResponse>({
    token,
    path: `/api/v1/ingestion/sessions/${sessionId}`,
    method: "GET",
  });
}

export function completeIngestionSession(
  token: string,
  sessionId: string
): Promise<CompleteIngestionSessionResponse> {
  return connectorCall<CompleteIngestionSessionResponse>({
    token,
    path: `/api/v1/ingestion/sessions/${sessionId}/complete`,
    body: {},
  });
}