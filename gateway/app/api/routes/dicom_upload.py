"""DICOM upload from a connector — the cloud end of the Connector → Gateway protocol.

POST /api/v1/ingestion/dicom-instances
    Authorization: Bearer oc_live_...        (scope ingestion:create — uploading an instance
                                             creates ingestion data; no new scope, so the
                                             v1.1 scope contract is unchanged)
    Content-Type: application/dicom          (one DICOM Part 10 file, raw body)
    X-Content-SHA256: <64 hex>               (SHA-256 of the exact body)
    X-Correlation-ID: <connector item id>    (optional, propagated to logs/events/jobs)

The body is streamed to a private temp file while being hashed; a mismatch with
X-Content-SHA256 is rejected before anything is persisted (transport integrity).
The file then goes through the SAME DicomIngestionService as every other entry
point — one pipeline, one set of invariants (write-once original, UID idempotency,
explicit conflicts, pending → stored). Organization and connector come only from
the credential.

    201 stored · 200 duplicate (same SOPInstanceUID + same SHA-256)
    400 INVALID_REQUEST (content type, missing/invalid/mismatching checksum, empty body)
    409 DICOM_INSTANCE_CONFLICT / DICOM_SERIES_CONFLICT · 413 PAYLOAD_TOO_LARGE
    422 DICOM_INVALID · 503 STORAGE_UNAVAILABLE / DATABASE_UNAVAILABLE
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import re
import tempfile
import uuid
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import JSONResponse

from app.api.dependencies import AppSettings, require_scope
from app.core.config import Settings
from app.domain.connectors.scopes import Scope
from app.domain.connectors.status import ConnectorContext
from app.domain.errors import InvalidRequest
from app.schemas.common import ErrorEnvelope
from app.services.dicom_ingestion import DicomIngestionService, IngestionOutcome
from app.services.patient_association import candidate_provider
from app.storage.factory import build_storage_provider

UPLOAD_PATH = "/api/v1/ingestion/dicom-instances"
_SHA256_HEX = re.compile(r"^[0-9a-f]{64}$")

ERRORS: dict[int | str, dict[str, object]] = {
    code: {"model": ErrorEnvelope} for code in (400, 401, 403, 409, 413, 422, 503)
}
router = APIRouter(prefix="/api/v1/ingestion", tags=["ingestion"], responses=ERRORS)


def get_ingestion_service(request: Request) -> DicomIngestionService:
    """Built on first use: the storage provider is only needed by this route, so a
    Gateway without storage configuration still serves every other endpoint."""
    service: DicomIngestionService | None = getattr(request.app.state, "dicom_ingestion", None)
    if service is None:
        settings: Settings = request.app.state.settings
        service = DicomIngestionService(
            request.app.state.sessionmaker,
            build_storage_provider(settings),
            verify_readback=settings.storage_verify_readback,
            processing_job_max_attempts=settings.processing_job_max_attempts,
            candidate_provider=candidate_provider(settings, request.app.state.sessionmaker),
        )
        request.app.state.dicom_ingestion = service
    return service


def _outcome_body(outcome: IngestionOutcome) -> dict[str, Any]:
    """PHI-free acknowledgement (technical ids, UIDs, checksum)."""
    return {
        "status": outcome.status,
        "duplicated": outcome.duplicated,
        "organizationId": str(outcome.organization_id),
        "studyId": str(outcome.study_id),
        "seriesId": str(outcome.series_id),
        "instanceId": str(outcome.instance_id),
        "studyInstanceUID": outcome.study_instance_uid,
        "seriesInstanceUID": outcome.series_instance_uid,
        "sopInstanceUID": outcome.sop_instance_uid,
        "sha256": outcome.sha256,
        "sizeBytes": outcome.size_bytes,
        "processingJobId": str(outcome.processing_job_id) if outcome.processing_job_id else None,
    }


async def _receive_to_file(request: Request, directory: str | None) -> tuple[Path, str, int]:
    fd, name = tempfile.mkstemp(prefix="ocular-upload-", suffix=".dcm", dir=directory)
    path = Path(name)
    digest = hashlib.sha256()
    size = 0
    try:
        with os.fdopen(fd, "wb") as handle:
            async for chunk in request.stream():
                if chunk:
                    digest.update(chunk)
                    size += len(chunk)
                    await asyncio.to_thread(handle.write, chunk)
    except BaseException:
        await asyncio.to_thread(path.unlink, True)
        raise
    return path, digest.hexdigest(), size


@router.post(
    "/dicom-instances",
    status_code=201,
    responses={200: {"description": "Idempotent replay (same SOPInstanceUID and SHA-256)"}},
)
async def upload_dicom_instance(
    request: Request,
    ctx: Annotated[ConnectorContext, Depends(require_scope(Scope.INGESTION_CREATE))],
    settings: AppSettings,
    service: Annotated[DicomIngestionService, Depends(get_ingestion_service)],
    content_type: Annotated[str | None, Header()] = None,
    content_sha256: Annotated[str | None, Header(alias="X-Content-SHA256")] = None,
) -> JSONResponse:
    if (content_type or "").split(";")[0].strip().lower() != "application/dicom":
        raise InvalidRequest("Content-Type must be application/dicom.")
    declared = (content_sha256 or "").strip().lower()
    if not _SHA256_HEX.match(declared):
        raise InvalidRequest("X-Content-SHA256 must be the hex SHA-256 of the body.")

    path, actual, size = await _receive_to_file(request, settings.dicom_upload_tmp_dir)
    try:
        if size == 0:
            raise InvalidRequest("Request body is empty.")
        if actual != declared:
            raise InvalidRequest("Body does not match X-Content-SHA256 (corrupted in transit).")
        outcome = await service.ingest_file(
            path, uuid.UUID(ctx.organization_id), connector_id=uuid.UUID(ctx.connector_id)
        )
    finally:
        await asyncio.to_thread(path.unlink, True)
    return JSONResponse(
        status_code=200 if outcome.duplicated else 201, content=_outcome_body(outcome)
    )
