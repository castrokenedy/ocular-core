"""Patient summary: the Gateway role may also read patients.name.

Why: the Imaging Workspace identifies the patient clinically (name, MRN, birth date,
sex). Its source of truth is the OCULAR PostgreSQL through the Gateway's tenant-scoped
GET /api/v1/imaging/patients/{id}/summary — never the transitional Supabase/Readdy
(docs/IDENTITY_ARCHITECTURE.md).

Minimal, explicit PII extension of 0007's column grants:

    before: id, organization_id, medical_record_number, dob, sex
    after:  id, organization_id, name, medical_record_number, dob, sex

email, phone, notes, status and every other column stay unreadable (column grants,
never `GRANT SELECT ON patients`). Rows remain limited by 0007's RLS policy to the
organization in context; the API additionally requires membership + an allowed role.

Forward-only on purpose: 0007 is already applied and is not edited.

Revision ID: 0008_patient_summary_name
Revises: 0007_patient_association
Create Date: 2026-10-06
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0008_patient_summary_name"
down_revision: str | None = "0007_patient_association"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("GRANT SELECT (name) ON patients TO ocular_gateway")


def downgrade() -> None:
    op.execute("REVOKE SELECT (name) ON patients FROM ocular_gateway")
