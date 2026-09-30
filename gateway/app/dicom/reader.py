"""Read a local DICOM Part 10 file without ever modifying it.

The original is an immutable source: it is opened read-only ("rb"), hashed
(SHA-256 over the exact bytes) and parsed with `stop_before_pixels=True`
(headers only — pixel data is neither decoded nor loaded). Nothing is written.
The file name is never used as clinical identity; identity comes from UIDs.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import pydicom
from pydicom import config as pydicom_config
from pydicom.dataset import Dataset
from pydicom.errors import InvalidDicomError

from app.dicom.checksum import sha256_file
from app.dicom.errors import FileTooLarge, FileUnreadable, NotDicom

DEFAULT_MAX_FILE_BYTES = 4 * 1024 * 1024 * 1024  # 4 GiB


def _silence_pydicom() -> None:
    """PHI guard. pydicom's own value validation warns AND logs the offending value
    (e.g. "Invalid value for VR DA: '<birth date>'"), and values are validated
    lazily on attribute access. The Gateway performs its own validation that never
    echoes values, so pydicom's reading validation is disabled and its logger is
    detached from the application logs."""
    pydicom_config.settings.reading_validation_mode = pydicom_config.IGNORE
    pydicom_logger = logging.getLogger("pydicom")
    pydicom_logger.handlers[:] = [logging.NullHandler()]
    pydicom_logger.propagate = False


_silence_pydicom()


@dataclass(frozen=True, slots=True)
class DicomFile:
    path: Path
    sha256: str
    size_bytes: int
    dataset: Dataset

    def __repr__(self) -> str:  # never dump the dataset (PHI) through repr
        return f"DicomFile(sha256={self.sha256[:12]}…, size_bytes={self.size_bytes})"


def read_dicom(path: Path, *, max_bytes: int = DEFAULT_MAX_FILE_BYTES) -> DicomFile:
    try:
        if not path.is_file():
            raise FileUnreadable("Path is not a regular file.")
        if path.stat().st_size > max_bytes:
            raise FileTooLarge("File exceeds the configured size limit.")
        sha256, size = sha256_file(path)
    except OSError as exc:
        raise FileUnreadable(f"File cannot be read ({type(exc).__name__}).") from None

    try:
        with path.open("rb") as handle:
            dataset = pydicom.dcmread(handle, stop_before_pixels=True, force=False)
    except InvalidDicomError:
        raise NotDicom("File is not a DICOM Part 10 file.") from None
    except OSError as exc:
        raise FileUnreadable(f"File cannot be read ({type(exc).__name__}).") from None
    except Exception as exc:  # truncated/corrupted content raises assorted errors
        raise NotDicom(f"DICOM structure could not be parsed ({type(exc).__name__}).") from None

    return DicomFile(path=path, sha256=sha256, size_bytes=size, dataset=dataset)
