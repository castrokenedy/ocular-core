"""SQLAlchemy models mirroring the existing Supabase/PostgreSQL pipeline schema.

Column sets were reconstructed from the frontend types (src/types/connector.ts)
and the writes performed by the temporary TypeScript adapter. Gateway additions
(additive + nullable):
  * ingestion_sessions.request_fingerprint   (0002)
  * processing_jobs.correlation_id           (0002)
  * connector_credentials.expires_at         (0003)
  * imaging_instances.sha256/size_bytes/storage_* (0005, Imaging Core tables)
  * patients: Clinical Core table, created if absent (0007; column-level read for the Gateway)
Run scripts/audit_schema.py against a live database before stamping.
"""

from app.models.base import Base
from app.models.connector import Connector, ConnectorCredential, Organization, OrgMember
from app.models.events import AuditLog, EventLog
from app.models.imaging import (
    ImagingDerivative,
    ImagingInstance,
    ImagingSeries,
    ImagingStudy,
    ImagingWorker,
)
from app.models.ingestion import IngestionSession
from app.models.patients import Patient
from app.models.processing import ProcessingJob

__all__ = [
    "AuditLog",
    "Base",
    "Connector",
    "ConnectorCredential",
    "EventLog",
    "ImagingDerivative",
    "ImagingInstance",
    "ImagingSeries",
    "ImagingStudy",
    "ImagingWorker",
    "IngestionSession",
    "OrgMember",
    "Organization",
    "Patient",
    "ProcessingJob",
]
