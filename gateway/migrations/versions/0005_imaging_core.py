"""Imaging Core persistence: imaging_studies / imaging_series / imaging_instances.

The three tables already exist in Supabase (Imaging Core, Sprint 02 — created by
the platform, column set in src/types/imaging.ts). This revision:

  * CREATE TABLE IF NOT EXISTS with the Sprint 02 column set, so a fresh
    database (dev/CI/Local Lab) is reproducible from migrations alone. On
    Supabase these statements are no-ops;
  * adds Gateway-owned columns (additive, nullable — invisible to the frontend):
      imaging_instances.sha256 / size_bytes / storage_provider / storage_bucket /
      storage_status / stored_at / updated_at;
  * tenant-scoped uniqueness enforced BY THE DATABASE (concurrent ingestion):
      imaging_studies_uid_uniq    (organization_id, study_instance_uid)   [exists in Supabase]
      imaging_series_uid_uniq     (organization_id, series_instance_uid)  [NEW]
      imaging_instances_sop_uniq  (organization_id, sop_instance_uid)     [exists in Supabase]
    Non-partial unique indexes: NULL UIDs (manual uploads from the frontend)
    stay allowed because PostgreSQL treats NULLs as distinct;
  * least-privilege grants + RLS policies for the `ocular_gateway` role (same
    model as 0004). No DELETE grant: originals are never deleted by the Gateway.

Existing database (Supabase): run scripts/audit_schema first. The only index
that may not exist there is imaging_series_uid_uniq; if legacy rows share a
SeriesInstanceUID inside one organization its creation fails and the duplicates
must be reconciled first (docs/STORAGE_CONSISTENCY.md §7).

No foreign keys to patients / exams / devices: those tables belong to the
platform (Readdy) and are not part of the Gateway's reproducible schema.

Revision ID: 0005_imaging_core
Revises: 0004_gateway_role_and_rls
Create Date: 2026-09-29
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0005_imaging_core"
down_revision: str | None = "0004_gateway_role_and_rls"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLE = "ocular_gateway"
ORG = "gateway_ctx_organization_id()"

TABLES = ("imaging_studies", "imaging_series", "imaging_instances")

STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS imaging_studies (
        id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        organization_id         uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
        patient_id              uuid,
        exam_id                 uuid,
        device_id               uuid,
        study_instance_uid      text,
        accession_number        text,
        study_date              date,
        study_time              text,
        study_description       text,
        modality                text,
        source                  text NOT NULL DEFAULT 'upload',
        status                  text NOT NULL DEFAULT 'received',
        match_result            text,
        match_confidence        double precision,
        patient_name_raw        text,
        patient_id_raw          text,
        patient_birth_date_raw  text,
        patient_sex_raw         text,
        metadata                jsonb DEFAULT '{}'::jsonb,
        received_at             timestamptz NOT NULL DEFAULT now(),
        created_at              timestamptz NOT NULL DEFAULT now(),
        updated_at              timestamptz
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS imaging_series (
        id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        organization_id     uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
        study_id            uuid NOT NULL REFERENCES imaging_studies(id) ON DELETE CASCADE,
        series_instance_uid text,
        series_number       integer,
        series_description  text,
        modality            text,
        body_part           text,
        laterality          text,
        instance_count      integer NOT NULL DEFAULT 0,
        metadata            jsonb DEFAULT '{}'::jsonb,
        created_at          timestamptz NOT NULL DEFAULT now(),
        updated_at          timestamptz
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS imaging_instances (
        id                          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        organization_id             uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
        study_id                    uuid NOT NULL REFERENCES imaging_studies(id) ON DELETE CASCADE,
        series_id                   uuid NOT NULL REFERENCES imaging_series(id) ON DELETE CASCADE,
        sop_instance_uid            text,
        sop_class_uid               text,
        instance_number             integer,
        storage_path                text NOT NULL,
        original_filename           text,
        mime_type                   text,
        transfer_syntax_uid         text,
        rows                        integer,
        columns                     integer,
        photometric_interpretation  text,
        bits_allocated              integer,
        bits_stored                 integer,
        number_of_frames            integer,
        metadata                    jsonb DEFAULT '{}'::jsonb,
        created_at                  timestamptz NOT NULL DEFAULT now()
    )
    """,
    # --- Gateway-owned columns (additive, nullable) ---------------------------
    "ALTER TABLE imaging_instances ADD COLUMN IF NOT EXISTS sha256 text",
    "ALTER TABLE imaging_instances ADD COLUMN IF NOT EXISTS size_bytes bigint",
    "ALTER TABLE imaging_instances ADD COLUMN IF NOT EXISTS storage_provider text",
    "ALTER TABLE imaging_instances ADD COLUMN IF NOT EXISTS storage_bucket text",
    # NULL = legacy row written by the frontend (object in Supabase Storage).
    # 'pending' = DB intent recorded, object not confirmed; 'stored' = verified.
    "ALTER TABLE imaging_instances ADD COLUMN IF NOT EXISTS storage_status text",
    "ALTER TABLE imaging_instances ADD COLUMN IF NOT EXISTS stored_at timestamptz",
    "ALTER TABLE imaging_instances ADD COLUMN IF NOT EXISTS updated_at timestamptz",
    # --- tenant-scoped uniqueness (idempotency lives in the database) ---------
    """
    CREATE UNIQUE INDEX IF NOT EXISTS imaging_studies_uid_uniq
        ON imaging_studies (organization_id, study_instance_uid)
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS imaging_series_uid_uniq
        ON imaging_series (organization_id, series_instance_uid)
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS imaging_instances_sop_uniq
        ON imaging_instances (organization_id, sop_instance_uid)
    """,
    "CREATE INDEX IF NOT EXISTS ix_imaging_series_study_id ON imaging_series (study_id)",
    "CREATE INDEX IF NOT EXISTS ix_imaging_instances_series_id ON imaging_instances (series_id)",
    "CREATE INDEX IF NOT EXISTS ix_imaging_instances_study_id ON imaging_instances (study_id)",
    # Reconciliation scans pending intents (tiny partial index).
    """
    CREATE INDEX IF NOT EXISTS ix_imaging_instances_pending
        ON imaging_instances (organization_id, created_at)
        WHERE storage_status = 'pending'
    """,
]

GRANTS = [
    "GRANT SELECT, INSERT ON imaging_studies TO ocular_gateway",
    "GRANT UPDATE (status, updated_at) ON imaging_studies TO ocular_gateway",
    "GRANT SELECT, INSERT ON imaging_series TO ocular_gateway",
    "GRANT UPDATE (instance_count, updated_at) ON imaging_series TO ocular_gateway",
    "GRANT SELECT, INSERT ON imaging_instances TO ocular_gateway",
    "GRANT UPDATE (storage_status, stored_at, updated_at) ON imaging_instances TO ocular_gateway",
]


def _policy_name(table: str, suffix: str) -> str:
    return f"ocular_gateway_{table}_{suffix}"


def upgrade() -> None:
    for statement in STATEMENTS:
        op.execute(statement)
    for statement in GRANTS:
        op.execute(statement)
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        for suffix, command, clauses in (
            ("select", "SELECT", f"USING (organization_id = {ORG})"),
            ("insert", "INSERT", f"WITH CHECK (organization_id = {ORG})"),
            (
                "update",
                "UPDATE",
                f"USING (organization_id = {ORG}) WITH CHECK (organization_id = {ORG})",
            ),
        ):
            name = _policy_name(table, suffix)
            op.execute(f"DROP POLICY IF EXISTS {name} ON {table}")
            op.execute(
                f"CREATE POLICY {name} ON {table} AS PERMISSIVE FOR {command} TO {ROLE} {clauses}"
            )


def downgrade() -> None:
    # Only Gateway-owned objects are removed. The tables themselves are kept: on
    # Supabase they belong to the platform and hold clinical data.
    for table in TABLES:
        for suffix in ("select", "insert", "update"):
            op.execute(f"DROP POLICY IF EXISTS {_policy_name(table, suffix)} ON {table}")
        op.execute(f"REVOKE ALL ON {table} FROM {ROLE}")
    op.execute("DROP INDEX IF EXISTS ix_imaging_instances_pending")
    op.execute("DROP INDEX IF EXISTS imaging_series_uid_uniq")
    # updated_at is kept: on Supabase it may predate this revision.
    for column in (
        "stored_at",
        "storage_status",
        "storage_bucket",
        "storage_provider",
        "size_bytes",
        "sha256",
    ):
        op.execute(f"ALTER TABLE imaging_instances DROP COLUMN IF EXISTS {column}")
