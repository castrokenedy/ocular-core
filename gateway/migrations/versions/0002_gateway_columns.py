"""Gateway-owned additive columns.

  * ingestion_sessions.request_fingerprint — payload fingerprint for
    IDEMPOTENCY_CONFLICT detection (NULL for sessions created by the TS adapter).
  * processing_jobs.correlation_id — first-class correlation id (also kept in
    metadata.correlation_id, as the contract requires).

Additive and nullable: safe on a live table (no rewrite, no default backfill),
and invisible to the existing frontend/adapter.

Revision ID: 0002_gateway_columns
Revises: 0001_baseline
Create Date: 2026-09-29
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0002_gateway_columns"
down_revision: str | None = "0001_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE ingestion_sessions ADD COLUMN IF NOT EXISTS request_fingerprint text")
    op.execute("ALTER TABLE processing_jobs ADD COLUMN IF NOT EXISTS correlation_id text")


def downgrade() -> None:
    op.execute("ALTER TABLE processing_jobs DROP COLUMN IF EXISTS correlation_id")
    op.execute("ALTER TABLE ingestion_sessions DROP COLUMN IF EXISTS request_fingerprint")
