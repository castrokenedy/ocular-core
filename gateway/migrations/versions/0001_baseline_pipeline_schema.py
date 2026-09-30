"""Baseline: pipeline schema as it exists in Supabase (Sprint 03/04A).

This revision describes tables the Gateway did NOT create. It is written to be
non-destructive:

  * every statement is CREATE ... IF NOT EXISTS — on a database that already has
    the tables it is a no-op (it never alters or drops existing objects);
  * downgrade is forbidden (it would drop clinical/pipeline data).

Existing database (Supabase/RDS with data):
    1. python -m scripts.audit_schema          # read-only compatibility report
    2. alembic stamp 0001_baseline             # record the baseline, run nothing
    3. alembic upgrade head                    # apply only additive revisions

Fresh database (local dev, CI, tests): `alembic upgrade head`.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-09-29
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0001_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS organizations (
        id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        name        text,
        created_at  timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS connectors (
        id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        organization_id   uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
        name              text NOT NULL,
        site_id           text,
        unit_name         text,
        version           text,
        status            text DEFAULT 'registered',
        queue_depth       integer,
        disk_usage        double precision,
        devices_detected  integer,
        last_seen_at      timestamptz,
        registered_at     timestamptz DEFAULT now(),
        metadata          jsonb DEFAULT '{}'::jsonb,
        created_at        timestamptz NOT NULL DEFAULT now(),
        updated_at        timestamptz
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_connectors_organization_id ON connectors (organization_id)",
    """
    CREATE TABLE IF NOT EXISTS connector_credentials (
        id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        organization_id  uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
        connector_id     uuid NOT NULL REFERENCES connectors(id) ON DELETE CASCADE,
        token_prefix     text,
        token_hash       text,
        scope            text DEFAULT 'ingest',
        status           text DEFAULT 'active',
        created_at       timestamptz NOT NULL DEFAULT now(),
        last_used_at     timestamptz,
        revoked_at       timestamptz,
        metadata         jsonb DEFAULT '{}'::jsonb
    )
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS connector_credentials_token_hash_key
        ON connector_credentials (token_hash)
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_connector_credentials_organization_id
        ON connector_credentials (organization_id)
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_connector_credentials_connector_id
        ON connector_credentials (connector_id)
    """,
    """
    CREATE TABLE IF NOT EXISTS ingestion_sessions (
        id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        organization_id     uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
        connector_id        uuid REFERENCES connectors(id) ON DELETE SET NULL,
        device_id           uuid,
        status              text NOT NULL DEFAULT 'created',
        idempotency_key     text,
        study_instance_uid  text,
        expected_instances  integer,
        received_instances  integer NOT NULL DEFAULT 0,
        started_at          timestamptz NOT NULL DEFAULT now(),
        last_activity_at    timestamptz,
        completed_at        timestamptz,
        error_code          text,
        error_message       text,
        metadata            jsonb DEFAULT '{}'::jsonb,
        created_at          timestamptz NOT NULL DEFAULT now(),
        updated_at          timestamptz
    )
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS ingestion_sessions_idem_uniq
        ON ingestion_sessions (organization_id, idempotency_key)
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_ingestion_sessions_organization_id
        ON ingestion_sessions (organization_id)
    """,
    """
    CREATE TABLE IF NOT EXISTS processing_jobs (
        id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        organization_id  uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
        type             text NOT NULL,
        entity_type      text,
        entity_id        uuid,
        status           text NOT NULL DEFAULT 'queued',
        attempts         integer NOT NULL DEFAULT 0,
        max_attempts     integer NOT NULL DEFAULT 5,
        priority         integer NOT NULL DEFAULT 0,
        created_at       timestamptz NOT NULL DEFAULT now(),
        started_at       timestamptz,
        completed_at     timestamptz,
        error            text,
        metadata         jsonb DEFAULT '{}'::jsonb,
        updated_at       timestamptz
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_processing_jobs_organization_id
        ON processing_jobs (organization_id)
    """,
    """
    CREATE TABLE IF NOT EXISTS event_log (
        id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        organization_id  uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
        event_id         uuid,
        event_type       text NOT NULL,
        event_version    integer DEFAULT 1,
        aggregate_type   text,
        aggregate_id     uuid,
        correlation_id   text,
        causation_id     text,
        payload          jsonb DEFAULT '{}'::jsonb,
        occurred_at      timestamptz NOT NULL DEFAULT now(),
        created_at       timestamptz NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_event_log_organization_id ON event_log (organization_id)",
    """
    CREATE TABLE IF NOT EXISTS audit_logs (
        id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        organization_id  uuid REFERENCES organizations(id) ON DELETE CASCADE,
        user_id          uuid,
        action           text NOT NULL,
        entity_type      text,
        entity_id        uuid,
        metadata         jsonb DEFAULT '{}'::jsonb,
        created_at       timestamptz NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_audit_logs_organization_id ON audit_logs (organization_id)",
]


def upgrade() -> None:
    for statement in STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    raise RuntimeError(
        "The baseline cannot be downgraded: it would drop pipeline/clinical tables "
        "the Gateway does not own."
    )
