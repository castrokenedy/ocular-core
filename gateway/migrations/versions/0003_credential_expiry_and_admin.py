"""Credential expiry, admin membership projection, completion-job lookup index.

  * connector_credentials.expires_at — nullable; NULL = never expires, so every
    pre-existing credential keeps working (no backfill).
  * org_members — CREATE TABLE IF NOT EXISTS: a no-op on Supabase, where the
    table already exists (the Admin API reads organization_id/user_id/role);
    created only on fresh databases (dev/CI).
  * ix_processing_jobs_entity (entity_type, entity_id) — built CONCURRENTLY so
    it does not block writes on a live table; used by the idempotent complete.

Revision ID: 0003_credential_expiry_and_admin
Revises: 0002_gateway_columns
Create Date: 2026-09-30
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0003_credential_expiry_and_admin"
down_revision: str | None = "0002_gateway_columns"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE connector_credentials ADD COLUMN IF NOT EXISTS expires_at timestamptz")
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS org_members (
            id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id  uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            user_id          uuid NOT NULL,
            role             text,
            created_at       timestamptz NOT NULL DEFAULT now(),
            UNIQUE (organization_id, user_id)
        )
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_org_members_user_id ON org_members (user_id)")
    with op.get_context().autocommit_block():
        op.execute(
            "CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_processing_jobs_entity "
            "ON processing_jobs (entity_type, entity_id)"
        )


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_processing_jobs_entity")
    op.execute("ALTER TABLE connector_credentials DROP COLUMN IF EXISTS expires_at")
    # org_members is intentionally kept: on existing databases it is a platform table.
