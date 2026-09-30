"""Structured DICOM validation.

    INVALID              the file cannot be used as a clinical instance
                         (unreadable, not DICOM, required UID missing/malformed,
                         inconsistent SOP Instance UID)
    VALID_WITH_WARNINGS  usable; some optional/recommended data is missing or
                         non-conformant (reported, never corrected)
    VALID                no findings

Issue messages name the attribute, never its value.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any

from app.dicom.checksum import sha256_file
from app.dicom.errors import DicomError
from app.dicom.identifiers import UidProblem, check_uid
from app.dicom.metadata import DicomMetadata, extract_metadata
from app.dicom.reader import DEFAULT_MAX_FILE_BYTES, DicomFile, read_dicom

_DICOM_DATE = re.compile(r"^\d{8}$")


class ValidationStatus(StrEnum):
    VALID = "VALID"
    VALID_WITH_WARNINGS = "VALID_WITH_WARNINGS"
    INVALID = "INVALID"


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True, slots=True)
class Issue:
    code: str
    severity: Severity
    message: str
    attribute: str | None = None


@dataclass(frozen=True, slots=True)
class ValidationResult:
    issues: tuple[Issue, ...] = ()

    @property
    def status(self) -> ValidationStatus:
        if any(i.severity is Severity.ERROR for i in self.issues):
            return ValidationStatus.INVALID
        if self.issues:
            return ValidationStatus.VALID_WITH_WARNINGS
        return ValidationStatus.VALID

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity is Severity.ERROR]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.severity is Severity.WARNING]

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "issues": [
                {
                    "code": i.code,
                    "severity": i.severity.value,
                    "attribute": i.attribute,
                    "message": i.message,
                }
                for i in self.issues
            ],
        }


@dataclass(frozen=True, slots=True)
class DicomInspection:
    """Outcome of reading + validating one original file."""

    path: Path
    validation: ValidationResult
    sha256: str | None = None
    size_bytes: int | None = None
    metadata: DicomMetadata | None = field(default=None, repr=False)


REQUIRED_UIDS = ("StudyInstanceUID", "SeriesInstanceUID", "SOPInstanceUID")


def _uid_issues(attribute: str, value: str | None, *, required: bool) -> list[Issue]:
    check = check_uid(value)
    if check.problem is None:
        return []
    if check.problem is UidProblem.MISSING:
        return [
            Issue(
                "UID_MISSING",
                Severity.ERROR if required else Severity.WARNING,
                f"{attribute} is missing.",
                attribute,
            )
        ]
    if check.problem is UidProblem.NON_CONFORMANT:
        return [
            Issue(
                "UID_NON_CONFORMANT",
                Severity.WARNING,
                f"{attribute} has a component with a leading zero (kept as-is).",
                attribute,
            )
        ]
    return [
        Issue(
            "UID_INVALID",
            Severity.ERROR,
            f"{attribute} is malformed ({check.problem.value}).",
            attribute,
        )
    ]


def validate_metadata(md: DicomMetadata, *, has_file_meta: bool) -> ValidationResult:
    ids = md.identifiers
    issues: list[Issue] = []

    for attribute, value in zip(
        REQUIRED_UIDS,
        (ids.study_instance_uid, ids.series_instance_uid, ids.sop_instance_uid),
        strict=True,
    ):
        issues += _uid_issues(attribute, value, required=True)
    # SOPClassUID: a missing value is tolerated; a malformed one signals corruption.
    issues += _uid_issues("SOPClassUID", ids.sop_class_uid, required=False)

    if not has_file_meta:
        issues.append(
            Issue("FILE_META_MISSING", Severity.WARNING, "File Meta Information is missing.")
        )
    else:
        if ids.transfer_syntax_uid is None:
            issues.append(
                Issue(
                    "TRANSFER_SYNTAX_MISSING",
                    Severity.WARNING,
                    "TransferSyntaxUID is missing from File Meta Information.",
                    "TransferSyntaxUID",
                )
            )
        if (
            ids.media_storage_sop_instance_uid is not None
            and ids.sop_instance_uid is not None
            and ids.media_storage_sop_instance_uid != ids.sop_instance_uid
        ):
            issues.append(
                Issue(
                    "SOP_INSTANCE_UID_MISMATCH",
                    Severity.ERROR,
                    "MediaStorageSOPInstanceUID differs from SOPInstanceUID.",
                    "MediaStorageSOPInstanceUID",
                )
            )

    uids = [ids.study_instance_uid, ids.series_instance_uid, ids.sop_instance_uid]
    present = [u for u in uids if u]
    if len(present) != len(set(present)):
        issues.append(
            Issue(
                "UID_REUSED",
                Severity.ERROR,
                "Study, Series and SOP Instance UIDs must be distinct.",
            )
        )

    if md.series.modality is None:
        issues.append(
            Issue("MODALITY_MISSING", Severity.WARNING, "Modality is missing.", "Modality")
        )
    if md.patient.patient_id is None:
        issues.append(
            Issue(
                "PATIENT_ID_MISSING",
                Severity.WARNING,
                "PatientID is missing; patient matching will require review.",
                "PatientID",
            )
        )
    for attribute, value in (
        ("StudyDate", md.clinical_text.study_date),
        ("PatientBirthDate", md.patient.patient_birth_date),
    ):
        if value is not None and not _DICOM_DATE.match(value):
            issues.append(
                Issue(
                    "DATE_MALFORMED", Severity.WARNING, f"{attribute} is not YYYYMMDD.", attribute
                )
            )
    img = md.image
    if (img.rows is None) != (img.columns is None):
        issues.append(
            Issue("IMAGE_DIMENSIONS_INCOMPLETE", Severity.WARNING, "Rows/Columns incomplete.")
        )
    if img.number_of_frames is not None and img.number_of_frames < 1:
        issues.append(
            Issue(
                "NUMBER_OF_FRAMES_INVALID",
                Severity.WARNING,
                "NumberOfFrames must be ≥ 1.",
                "NumberOfFrames",
            )
        )
    return ValidationResult(tuple(issues))


def inspect_file(path: Path, *, max_bytes: int = DEFAULT_MAX_FILE_BYTES) -> DicomInspection:
    """Read (read-only), checksum, extract and validate. Never raises for bad input."""
    try:
        dicom_file: DicomFile = read_dicom(path, max_bytes=max_bytes)
    except DicomError as exc:
        sha256 = size = None
        if exc.code == "NOT_DICOM":
            # The bytes were readable: keep their checksum for traceability.
            sha256, size = sha256_file(path)
        return DicomInspection(
            path=path,
            validation=ValidationResult((Issue(exc.code, Severity.ERROR, str(exc)),)),
            sha256=sha256,
            size_bytes=size,
        )

    metadata = extract_metadata(dicom_file.dataset)
    has_file_meta = bool(getattr(dicom_file.dataset, "file_meta", None))
    return DicomInspection(
        path=path,
        validation=validate_metadata(metadata, has_file_meta=has_file_meta),
        sha256=dicom_file.sha256,
        size_bytes=dicom_file.size_bytes,
        metadata=metadata,
    )
