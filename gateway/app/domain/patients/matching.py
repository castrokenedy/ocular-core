"""Conservative patient matching — input preparation and decision rules.

No automatic association is performed yet. This module defines WHAT a future
matcher may conclude, so that a wrong silent association is impossible by design:

  * a name alone never matches (not even name + birth date: that yields
    UNMATCHED for human review);
  * MATCHED requires a trusted external identifier (PatientID within the same
    issuer) that points to exactly ONE patient, with no contradicting
    birth date, sex or family name;
  * several patients sharing the identifier, or contradicting demographics
    → CONFLICT;
  * anything else → UNMATCHED.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from app.dicom.metadata import DicomMetadata
from app.domain.imaging.records import parse_dicom_date


class MatchOutcome(StrEnum):
    MATCHED = "MATCHED"
    UNMATCHED = "UNMATCHED"
    CONFLICT = "CONFLICT"


def normalize_name_component(raw: str | None) -> str | None:
    """Uppercase, accents removed, whitespace collapsed. For comparison only."""
    if raw is None:
        return None
    decomposed = unicodedata.normalize("NFKD", raw)
    ascii_only = "".join(c for c in decomposed if not unicodedata.combining(c))
    collapsed = " ".join(ascii_only.upper().split())
    return collapsed or None


_SEX_CODES = {
    "F": "F", "FEMALE": "F", "FEMININO": "F",
    "M": "M", "MALE": "M", "MASCULINO": "M",
    "O": "O", "OTHER": "O", "OUTRO": "O",
}  # fmt: skip


def normalize_sex(raw: str | None) -> str | None:
    """DICOM PatientSex vocabulary (F/M/O). Unrecognized values → None (not compared)."""
    key = normalize_name_component(raw)
    return _SEX_CODES.get(key) if key else None


@dataclass(frozen=True, slots=True, repr=False)
class PatientMatchingInput:
    external_id: str | None
    issuer: str | None
    family_name: str | None
    given_name: str | None
    birth_date: date | None
    sex: str | None

    def __repr__(self) -> str:  # PHI container
        return "PatientMatchingInput(<redacted>)"

    @classmethod
    def from_metadata(cls, metadata: DicomMetadata) -> PatientMatchingInput:
        p = metadata.patient
        family = given = None
        if p.patient_name:
            parts = p.patient_name.split("^")
            family = normalize_name_component(parts[0])
            given = normalize_name_component(parts[1]) if len(parts) > 1 else None
        sex = (p.patient_sex or "").strip().upper() or None
        return cls(
            external_id=(p.patient_id or "").strip() or None,
            issuer=(p.issuer_of_patient_id or "").strip() or None,
            family_name=family,
            given_name=given,
            birth_date=parse_dicom_date(p.patient_birth_date),
            sex=sex if sex in {"F", "M", "O"} else None,
        )


@dataclass(frozen=True, slots=True, repr=False)
class PatientCandidate:
    patient_id: str
    external_id: str | None
    issuer: str | None
    family_name: str | None
    birth_date: date | None
    sex: str | None

    def __repr__(self) -> str:
        return f"PatientCandidate(patient_id={self.patient_id!r}, <redacted>)"


@dataclass(frozen=True, slots=True)
class MatchDecision:
    outcome: MatchOutcome
    reason: str
    patient_id: str | None = None


def _contradicts(a: object | None, b: object | None) -> bool:
    return a is not None and b is not None and a != b


def decide_match(
    subject: PatientMatchingInput, candidates: list[PatientCandidate]
) -> MatchDecision:
    if subject.external_id is None:
        return MatchDecision(MatchOutcome.UNMATCHED, "no_trusted_identifier")

    same_id = [
        c for c in candidates if c.external_id == subject.external_id and c.issuer == subject.issuer
    ]
    if not same_id:
        return MatchDecision(MatchOutcome.UNMATCHED, "identifier_not_found")
    if len(same_id) > 1:
        return MatchDecision(MatchOutcome.CONFLICT, "identifier_shared_by_several_patients")

    candidate = same_id[0]
    if _contradicts(subject.birth_date, candidate.birth_date):
        return MatchDecision(MatchOutcome.CONFLICT, "birth_date_mismatch")
    if _contradicts(subject.sex, candidate.sex):
        return MatchDecision(MatchOutcome.CONFLICT, "sex_mismatch")
    if _contradicts(subject.family_name, normalize_name_component(candidate.family_name)):
        return MatchDecision(MatchOutcome.CONFLICT, "family_name_mismatch")
    return MatchDecision(MatchOutcome.MATCHED, "unique_identifier", candidate.patient_id)
