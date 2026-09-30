"""DICOM reading errors. Messages never contain dataset values (PHI)."""

from __future__ import annotations


class DicomError(Exception):
    code = "DICOM_ERROR"


class FileUnreadable(DicomError):
    """The file does not exist, is not a regular file, or cannot be opened."""

    code = "FILE_UNREADABLE"


class NotDicom(DicomError):
    """The bytes are not a DICOM Part 10 file (no 'DICM' preamble / unparsable)."""

    code = "NOT_DICOM"


class FileTooLarge(DicomError):
    code = "FILE_TOO_LARGE"
