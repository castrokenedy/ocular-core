"""DICOM foundation: read-only parsing, checksum, metadata extraction, validation.

No networking (no C-STORE/DICOMweb) and no pixel processing in this package.
"""

from app.dicom.checksum import sha256_file
from app.dicom.errors import DicomError, FileTooLarge, FileUnreadable, NotDicom
from app.dicom.identifiers import UidCheck, UidProblem, check_uid
from app.dicom.metadata import DicomMetadata, PatientPhi, extract_metadata
from app.dicom.reader import DicomFile, read_dicom
from app.dicom.validator import (
    DicomInspection,
    Issue,
    Severity,
    ValidationResult,
    ValidationStatus,
    inspect_file,
    validate_metadata,
)

__all__ = [
    "DicomError",
    "DicomFile",
    "DicomInspection",
    "DicomMetadata",
    "FileTooLarge",
    "FileUnreadable",
    "Issue",
    "NotDicom",
    "PatientPhi",
    "Severity",
    "UidCheck",
    "UidProblem",
    "ValidationResult",
    "ValidationStatus",
    "check_uid",
    "extract_metadata",
    "inspect_file",
    "read_dicom",
    "sha256_file",
    "validate_metadata",
]
