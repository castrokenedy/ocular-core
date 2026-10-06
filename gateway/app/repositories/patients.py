from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.patients.matching import PatientCandidate, normalize_sex
from app.models import Patient

# Two rows already prove ambiguity (CONFLICT); a third is never needed. The lookup is an
# exact match on the (organization_id, medical_record_number) index — never a scan.
CANDIDATE_LIMIT = 2


def _as_date(value: object) -> date | None:
    if isinstance(value, date):
        return value
    if isinstance(value, str):  # pre-existing schemas may type dob as text
        try:
            return date.fromisoformat(value.strip()[:10])
        except ValueError:
            return None
    return None


@dataclass(frozen=True, slots=True, repr=False)
class PatientSummaryRecord:
    """Clinical identification for the Imaging Workspace. PHI: never log or repr it."""

    id: uuid.UUID
    name: str
    medical_record_number: str | None
    dob: date | None
    sex: str | None

    def __repr__(self) -> str:
        return f"PatientSummaryRecord(id={self.id!s}, <redacted>)"


class PatientRepository:
    """Column grants (0007 + 0008): id, organization_id, name, medical_record_number, dob, sex.
    Always select those columns explicitly — never the whole entity."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_medical_record_number(
        self, organization_id: uuid.UUID, medical_record_number: str
    ) -> list[PatientCandidate]:
        rows = await self._session.execute(
            select(Patient.id, Patient.medical_record_number, Patient.dob, Patient.sex)
            .where(
                Patient.organization_id == organization_id,
                Patient.medical_record_number == medical_record_number,
            )
            .order_by(Patient.id)
            .limit(CANDIDATE_LIMIT)
        )
        return [
            PatientCandidate(
                patient_id=str(row.id),
                external_id=row.medical_record_number,
                issuer=None,  # patients has no assigning-authority column
                family_name=None,  # free-text name: never compared (no fuzzy matching)
                birth_date=_as_date(row.dob),
                sex=normalize_sex(row.sex),
            )
            for row in rows
        ]

    async def exists(self, organization_id: uuid.UUID, patient_id: uuid.UUID) -> bool:
        found = await self._session.scalar(
            select(Patient.id).where(
                Patient.organization_id == organization_id, Patient.id == patient_id
            )
        )
        return found is not None

    async def get_summary(
        self, organization_id: uuid.UUID, patient_id: uuid.UUID
    ) -> PatientSummaryRecord | None:
        """Tenant-scoped: a patient of another organization is indistinguishable from none."""
        row = (
            await self._session.execute(
                select(
                    Patient.id,
                    Patient.name,
                    Patient.medical_record_number,
                    Patient.dob,
                    Patient.sex,
                ).where(Patient.organization_id == organization_id, Patient.id == patient_id)
            )
        ).one_or_none()
        if row is None:
            return None
        return PatientSummaryRecord(
            id=row.id,
            name=row.name,
            medical_record_number=row.medical_record_number,
            dob=_as_date(row.dob),
            sex=row.sex,
        )
