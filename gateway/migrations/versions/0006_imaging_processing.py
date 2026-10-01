"""Imaging processing: job leases, derivatives, instance processing state, worker registry.

  * processing_jobs (+ nullable columns): worker_id, lease_expires_at, next_attempt_at,
    last_error_code, pipeline_version. Claim = UPDATE ... WHERE id = (SELECT ... FOR
    UPDATE SKIP LOCKED): two workers never hold the same job; an expired lease makes a
    crashed worker's job claimable again.
    ux_processing_jobs_imaging (entity_id, type, pipeline_version) WHERE
    entity_type = 'imaging_instance' — at most one processing job per instance and
    pipeline version (automatic trigger + backfill can never duplicate).
  * imaging_instances (+ nullable columns): processing_status, processing_classification,
    processing_error_code, processing_pipeline_version, processed_at, processing_metadata.
    NULL = not processed yet (rows from the frontend and from before this revision).
  * imaging_derivatives: versioned products of an immutable original (thumbnail,
    preview, ...). Provenance = instance + source_sha256 + pipeline name/version +
    renderer version + frame. The unique index makes derivative creation idempotent
    under concurrency. (The platform's `image_derivatives` table is left untouched.)
  * imaging_workers: heartbeat registry (health without an HTTP server).
  * role ocular_worker (NOLOGIN, no BYPASSRLS): claims jobs across tenants (the queue
    holds no PHI) but reads/writes imaging data only inside the organization context
    it sets per job (RLS). No DELETE anywhere.

Revision ID: 0006_imaging_processing
Revises: 0005_imaging_core
Create Date: 2026-09-30
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0006_imaging_processing"
down_revision: str | None = "0005_imaging_core"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ORG = "gateway_ctx_organization_id()"
WORKER = "ocular_worker"

JOB_COLUMNS = {
    "worker_id": "text",
    "lease_expires_at": "timestamptz",
    "next_attempt_at": "timestamptz",
    "last_error_code": "text",
    "pipeline_version": "integer",
}
INSTANCE_COLUMNS = {
    "processing_status": "text",
    "processing_classification": "text",
    "processing_error_code": "text",
    "processing_pipeline_version": "integer",
    "processed_at": "timestamptz",
    "processing_metadata": "jsonb",
}

STATEMENTS = [
    *(f"ALTER TABLE processing_jobs ADD COLUMN IF NOT EXISTS {c} {t}" for c, t in JOB_COLUMNS.items()),
    *(f"ALTER TABLE imaging_instances ADD COLUMN IF NOT EXISTS {c} {t}"
      for c, t in INSTANCE_COLUMNS.items()),  # fmt: skip
    """
    CREATE UNIQUE INDEX IF NOT EXISTS ux_processing_jobs_imaging
        ON processing_jobs (entity_id, type, pipeline_version)
        WHERE entity_type = 'imaging_instance'
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_processing_jobs_claim
        ON processing_jobs (type, status, next_attempt_at, priority, created_at)
        WHERE entity_type = 'imaging_instance'
    """,
    """
    CREATE TABLE IF NOT EXISTS imaging_derivatives (
        id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        organization_id    uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
        instance_id        uuid NOT NULL REFERENCES imaging_instances(id) ON DELETE CASCADE,
        study_id           uuid NOT NULL,
        series_id          uuid NOT NULL,
        derivative_type    text NOT NULL,
        mime_type          text NOT NULL,
        storage_key        text NOT NULL,
        storage_provider   text NOT NULL,
        storage_bucket     text,
        width              integer,
        height             integer,
        frame_index        integer,
        size_bytes         bigint,
        source_sha256      text NOT NULL,
        derivative_sha256  text NOT NULL,
        pipeline_name      text NOT NULL,
        pipeline_version   integer NOT NULL,
        renderer_version   integer NOT NULL,
        rendering_params   jsonb DEFAULT '{}'::jsonb,
        status             text NOT NULL DEFAULT 'READY',
        created_at         timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS ux_imaging_derivatives_provenance
        ON imaging_derivatives (organization_id, instance_id, source_sha256, derivative_type,
                                pipeline_name, pipeline_version, renderer_version,
                                (COALESCE(frame_index, -1)))
    """,
    "CREATE INDEX IF NOT EXISTS ix_imaging_derivatives_instance ON imaging_derivatives (instance_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ux_imaging_derivatives_key ON imaging_derivatives (storage_key)",
    """
    CREATE TABLE IF NOT EXISTS imaging_workers (
        worker_id          text PRIMARY KEY,
        hostname           text,
        pipeline_version   integer,
        started_at         timestamptz NOT NULL DEFAULT now(),
        last_heartbeat_at  timestamptz NOT NULL DEFAULT now(),
        jobs_processed     integer NOT NULL DEFAULT 0,
        status             text NOT NULL DEFAULT 'running'
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_imaging_studies_patient ON imaging_studies (organization_id, patient_id, study_date)",
]

WORKER_GRANTS = [
    "GRANT USAGE ON SCHEMA public TO ocular_worker",
    "GRANT EXECUTE ON FUNCTION gateway_ctx_organization_id() TO ocular_worker",
    "GRANT SELECT ON processing_jobs TO ocular_worker",
    "GRANT UPDATE (status, attempts, started_at, completed_at, error, updated_at, worker_id,"
    " lease_expires_at, next_attempt_at, last_error_code) ON processing_jobs TO ocular_worker",
    "GRANT SELECT ON imaging_studies, imaging_series, imaging_instances TO ocular_worker",
    "GRANT UPDATE (processing_status, processing_classification, processing_error_code,"
    " processing_pipeline_version, processed_at, processing_metadata, updated_at)"
    " ON imaging_instances TO ocular_worker",
    "GRANT SELECT, INSERT ON imaging_derivatives TO ocular_worker",
    "GRANT INSERT ON event_log, audit_logs TO ocular_worker",
    "GRANT SELECT, INSERT, UPDATE ON imaging_workers TO ocular_worker",
    # the HTTP gateway (Viewer API) reads derivatives and worker health
    "GRANT SELECT ON imaging_derivatives TO ocular_gateway",
    "GRANT SELECT ON imaging_workers TO ocular_gateway",
]

# (table, suffix, role, command, clauses)
POLICIES = [
    # The queue carries only ids/codes/checksums (no PHI): claimable across tenants.
    ("processing_jobs", "worker_select", WORKER, "SELECT", "USING (true)"),
    ("processing_jobs", "worker_update", WORKER, "UPDATE", "USING (true) WITH CHECK (true)"),
    ("imaging_studies", "worker_select", WORKER, "SELECT", f"USING (organization_id = {ORG})"),
    ("imaging_series", "worker_select", WORKER, "SELECT", f"USING (organization_id = {ORG})"),
    ("imaging_instances", "worker_select", WORKER, "SELECT", f"USING (organization_id = {ORG})"),
    ("imaging_instances", "worker_update", WORKER, "UPDATE",
     f"USING (organization_id = {ORG}) WITH CHECK (organization_id = {ORG})"),
    ("imaging_derivatives", "worker_select", WORKER, "SELECT", f"USING (organization_id = {ORG})"),
    ("imaging_derivatives", "worker_insert", WORKER, "INSERT", f"WITH CHECK (organization_id = {ORG})"),
    ("event_log", "worker_insert", WORKER, "INSERT", f"WITH CHECK (organization_id = {ORG})"),
    ("audit_logs", "worker_insert", WORKER, "INSERT", f"WITH CHECK (organization_id = {ORG})"),
    ("imaging_workers", "worker_all", WORKER, "ALL", "USING (true) WITH CHECK (true)"),
    ("imaging_derivatives", "select", "ocular_gateway", "SELECT", f"USING (organization_id = {ORG})"),
    ("imaging_workers", "select", "ocular_gateway", "SELECT", "USING (true)"),
]  # fmt: skip


def _name(table: str, suffix: str, role: str) -> str:
    prefix = "ocular_worker" if role == WORKER else "ocular_gateway"
    return f"{prefix}_{table}_{suffix.removeprefix('worker_')}"


def upgrade() -> None:
    for statement in STATEMENTS:
        op.execute(statement)
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{WORKER}') THEN
                CREATE ROLE {WORKER} NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
            END IF;
        END
        $$
        """
    )
    for statement in WORKER_GRANTS:
        op.execute(statement)
    for table in ("imaging_derivatives", "imaging_workers"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    for table, suffix, role, command, clauses in POLICIES:
        name = _name(table, suffix, role)
        op.execute(f"DROP POLICY IF EXISTS {name} ON {table}")
        op.execute(f"CREATE POLICY {name} ON {table} AS PERMISSIVE FOR {command} TO {role} {clauses}")


def downgrade() -> None:
    for table, suffix, role, _command, _clauses in POLICIES:
        op.execute(f"DROP POLICY IF EXISTS {_name(table, suffix, role)} ON {table}")
    for table in ("processing_jobs", "imaging_studies", "imaging_series", "imaging_instances",
                  "event_log", "audit_logs"):  # fmt: skip
        op.execute(f"REVOKE ALL ON {table} FROM {WORKER}")
    op.execute("DROP TABLE IF EXISTS imaging_workers")
    op.execute("DROP TABLE IF EXISTS imaging_derivatives")
    op.execute("DROP INDEX IF EXISTS ix_imaging_studies_patient")
    op.execute("DROP INDEX IF EXISTS ix_processing_jobs_claim")
    op.execute("DROP INDEX IF EXISTS ux_processing_jobs_imaging")
    for column in INSTANCE_COLUMNS:
        op.execute(f"ALTER TABLE imaging_instances DROP COLUMN IF EXISTS {column}")
    for column in JOB_COLUMNS:
        op.execute(f"ALTER TABLE processing_jobs DROP COLUMN IF EXISTS {column}")
    op.execute(f"REVOKE EXECUTE ON FUNCTION gateway_ctx_organization_id() FROM {WORKER}")
    op.execute(f"REVOKE USAGE ON SCHEMA public FROM {WORKER}")
    # the role is kept (other logins may be members)
