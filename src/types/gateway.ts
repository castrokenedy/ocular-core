// Contratos estáveis da API do Ocular Gateway (v1).
// Estes tipos refletem GATEWAY_API_CONTRACT.md e deverão ser reproduzidos pelo
// futuro Ocular Gateway Python/FastAPI — permitindo migração sem alterar o frontend.

import type { Connector, ConnectorCredential, IngestionSession } from "@/types/connector";

// --- Error model -----------------------------------------------------------
export interface GatewayErrorPayload {
  code: string;
  message: string;
  requestId?: string;
  correlationId?: string;
}

export interface GatewayErrorEnvelope {
  error: GatewayErrorPayload;
}

// --- Connector API (machine-to-machine) ------------------------------------
export interface ConnectorIdentity {
  connectorId: string;
  organizationId: string;
  connectorName: string;
  scope: string | null;
  status: "authenticated";
}

export interface HeartbeatRequest {
  version?: string;
  queueDepth?: number;
  diskUsagePercent?: number;
  status?: string;
  devicesDetected?: number;
}

export interface HeartbeatResponse {
  accepted: boolean;
  serverTime: string;
  connectorId: string;
  status: string;
}

export interface CreateIngestionRequest {
  studyInstanceUID?: string;
  expectedInstances?: number;
  source?: string;
  metadata?: Record<string, unknown>;
}

export interface CreateIngestionResponse {
  session: IngestionSession;
  duplicated: boolean;
}

export interface GetIngestionSessionResponse {
  session: IngestionSession;
}

export interface CompleteIngestionSessionResponse {
  accepted: boolean;
  sessionId: string;
  status: string;
  processingJobId: string | null;
}

// --- Health ----------------------------------------------------------------
export interface HealthLiveResponse {
  status: "ok";
}

export interface HealthReadyResponse {
  status: "ready" | "not_ready";
  checks: { database: string };
}

// --- Admin API (user JWT) --------------------------------------------------
export interface RegisterConnectorResponse {
  connector: Connector;
  credential: ConnectorCredential;
  token: string;
}

export interface IssueCredentialResponse {
  credential: ConnectorCredential;
  token: string;
}

export interface RevokeResponse {
  revoked: boolean;
}