"""Processing job vocabulary. Jobs are persisted in v0.1; no worker executes them yet."""

from __future__ import annotations

from enum import StrEnum


class JobType(StrEnum):
    DICOM_VALIDATION = "dicom_validation"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    RETRYING = "retrying"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobPriority:
    NORMAL = 0
