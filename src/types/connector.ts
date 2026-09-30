// Tipos do pipeline de integração: Connector (agente on-premises),
// credenciais, sessões de ingestão, jobs de processamento assíncrono e event log.
// Preparação de fundação para evoluir de 1 para 1000+ clínicas sem reconstruir o domínio.

export type ConnectorStatus =
  | "registered"
  | "online"
  | "offline"
  | "degraded"
  | "revoked"
  | "unknown";

export interface Connector {
  id: string;
  organization_id: string;
  name: string;
  site_id: string | null;
  unit_name: string | null;
  version: string | null;
  status: string | null;
  queue_depth: number | null;
  disk_usage: number | null;
  devices_detected: number | null;
  last_seen_at: string | null;
  registered_at: string | null;
  metadata: Record<string, unknown> | null;
  created_at: string;
  updated_at: string | null;
}

export interface ConnectorInput {
  name: string;
  siteId?: string | null;
  unitName?: string | null;
  version?: string | null;
}

export interface HeartbeatMetrics {
  queueDepth?: number;
  diskUsage?: number;
  devicesDetected?: number;
  version?: string;
}

export type CredentialStatus = "active" | "revoked";

export interface ConnectorCredential {
  id: string;
  organization_id: string;
  connector_id: string;
  token_prefix: string | null;
  token_hash: string | null;
  scope: string | null;
  status: string | null;
  created_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
  metadata: Record<string, unknown> | null;
}

// O token em texto puro só existe no momento da emissão — nunca é armazenado.
export interface IssuedCredential {
  credential: ConnectorCredential;
  token: string;
}

export type CredentialRejectionReason = "accepted" | "not_found" | "revoked";

export interface CredentialValidationResult {
  accepted: boolean;
  reason: CredentialRejectionReason;
  connectorId?: string | null;
  scope?: string | null;
}

export type IngestionStatus =
  | "created"
  | "receiving"
  | "validating"
  | "matching"
  | "processing"
  | "ready"
  | "unmatched"
  | "error"
  | "completed"
  | "duplicate";

export interface IngestionSession {
  id: string;
  organization_id: string;
  connector_id: string | null;
  device_id: string | null;
  status: string;
  idempotency_key: string | null;
  study_instance_uid: string | null;
  expected_instances: number | null;
  received_instances: number;
  started_at: string;
  last_activity_at: string | null;
  completed_at: string | null;
  error_code: string | null;
  error_message: string | null;
  metadata: Record<string, unknown> | null;
  created_at: string;
  updated_at: string | null;
}

export interface CreateIngestionInput {
  connectorId?: string | null;
  deviceId?: string | null;
  idempotencyKey: string;
  studyInstanceUid?: string | null;
  expectedInstances?: number | null;
}

export interface CreateIngestionResult {
  session: IngestionSession;
  duplicated: boolean;
}

export type ProcessingJobStatus =
  | "queued"
  | "running"
  | "retrying"
  | "succeeded"
  | "failed"
  | "cancelled";

export interface ProcessingJob {
  id: string;
  organization_id: string;
  type: string;
  entity_type: string | null;
  entity_id: string | null;
  status: string;
  attempts: number;
  max_attempts: number;
  priority: number;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  error: string | null;
  metadata: Record<string, unknown> | null;
  updated_at: string | null;
}

export interface CreateJobInput {
  type: string;
  entityType?: string | null;
  entityId?: string | null;
  priority?: number;
  maxAttempts?: number;
  metadata?: Record<string, unknown>;
}

export interface EventLogEntry {
  id: string;
  organization_id: string;
  event_id: string | null;
  event_type: string;
  event_version: number | null;
  aggregate_type: string | null;
  aggregate_id: string | null;
  correlation_id: string | null;
  causation_id: string | null;
  payload: Record<string, unknown> | null;
  occurred_at: string;
  created_at: string;
}