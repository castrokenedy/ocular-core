"""Patient association: candidate lookup by MRN + explicit study→patient link.

Target: the OCULAR-controlled PostgreSQL (Clinical Core system of record — Local Lab
now, managed PostgreSQL on AWS later). NOT to be run against an external/transitional
database (Supabase/Readdy) — and never against any existing database without a schema
audit first (scripts/audit_schema.py).

  * patients — CREATE TABLE IF NOT EXISTS (column set of src/types/clinical.ts). When
    the table already exists it is left untouched: no second, parallel patients table.
    Requirement for an existing table: columns id, organization_id,
    medical_record_number, dob, sex (the column grants below fail otherwise — by
    design, the migration then aborts in its transaction). `dob` may be date or text.
  * ix_patients_org_mrn (organization_id, medical_record_number) — candidate
    retrieval is an exact, indexed lookup inside one organization (never a scan of
    all patients, never fuzzy). Not UNIQUE: two patients sharing an MRN must be
    visible as a CONFLICT, not rejected by the database.
  * ocular_gateway may read ONLY id, organization_id, medical_record_number, dob
    and sex (column grants: no name, e-mail or phone), scoped by RLS to the
    organization in context.
  * ocular_gateway may update imaging_studies.patient_id / match_result (the link
    itself; the row is still RLS-scoped by 0005's update policy).

Revision ID: 0007_patient_association
Revises: 0006_imaging_processing
Create Date: 2026-10-01
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0007_patient_association"
down_revision: str | None = "0006_imaging_processing"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLE = "ocular_gateway"
ORG = "gateway_ctx_organization_id()"
POLICY = "ocular_gateway_patients_select"

STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS patients (
        id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        organization_id         uuid REFERENCES organizations(id) ON DELETE CASCADE,
        name                    text NOT NULL,
        medical_record_number   text,
        dob                     date,
        sex                     text,
        email                   text,
        phone                   text,
        notes                   text,
        status                  text NOT NULL DEFAULT 'active',
        created_at              timestamptz NOT NULL DEFAULT now(),
        updated_at              timestamptz
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_patients_org_mrn"
    " ON patients (organization_id, medical_record_number)"
    " WHERE medical_record_number IS NOT NULL",
    "GRANT SELECT (id, organization_id, medical_record_number, dob, sex)"
    f" ON patients TO {ROLE}",
    "GRANT UPDATE (patient_id, match_result) ON imaging_studies TO ocular_gateway",
    "ALTER TABLE patients ENABLE ROW LEVEL SECURITY",
    f"DROP POLICY IF EXISTS {POLICY} ON patients",
    f"CREATE POLICY {POLICY} ON patients AS PERMISSIVE FOR SELECT TO {ROLE}"
    f" USING (organization_id = {ORG})",
]


def upgrade() -> None:
    for statement in STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    # The patients table is kept: it holds clinical data (never dropped by a downgrade).
    op.execute(f"DROP POLICY IF EXISTS {POLICY} ON patients")
    op.execute(f"REVOKE ALL ON patients FROM {ROLE}")
    op.execute(f"REVOKE UPDATE (patient_id, match_result) ON imaging_studies FROM {ROLE}")
    op.execute("DROP INDEX IF EXISTS ix_patients_org_mrn")
