"""Viewer API (user JWT, same identity/membership resolution as the Admin API; roles in
VIEWER_ALLOWED_ROLES). Contract: docs/VIEWER_API_CONTRACT.md.

GET /api/v1/imaging/patients/{patient_id}/summary         → name/MRN/dob/sex (5 fields)
GET /api/v1/imaging/patients/{patient_id}/timeline
GET /api/v1/imaging/studies/{study_id}
GET /api/v1/imaging/studies/{study_id}/series
GET /api/v1/imaging/series/{series_id}/instances
GET /api/v1/imaging/instances/{instance_id}
GET /api/v1/imaging/instances/{instance_id}/derivatives
GET /api/v1/imaging/derivatives/{derivative_id}/access      → temporary signed URL

Tenant isolation: organization only from the membership; another organization's
resource → 404 NOT_FOUND (indistinguishable from missing). The signed URL is
returned to the caller only — it is never logged.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request

from app.api.dependencies import AppSettings, DbSession
from app.api.routes.admin import ERRORS
from app.core.admin_auth import AdminTokenVerifier
from app.core.context import organization_id_var
from app.core.security import extract_bearer_token
from app.domain.errors import Unauthenticated
from app.imaging.vocabulary import ClinicalModality, Laterality, ProcessingStatus
from app.schemas.viewer import (
    DerivativeAccess,
    DerivativeList,
    InstanceDetail,
    InstancePage,
    PatientSummary,
    SeriesPage,
    StudyDetail,
    TimelinePage,
)
from app.services.admin import resolve_admin_context
from app.services.viewer import TimelineFilters, ViewerService
from app.storage import ObjectStorageProvider
from app.storage.factory import build_storage_provider

router = APIRouter(prefix="/api/v1/imaging", tags=["viewer"], responses=ERRORS)


async def get_viewer(
    request: Request,
    session: DbSession,
    settings: AppSettings,
    authorization: Annotated[str | None, Header(include_in_schema=False)] = None,
    organization_header: Annotated[str | None, Header(alias="X-Organization-ID")] = None,
) -> ViewerService:
    token = extract_bearer_token(authorization)
    if token is None:
        raise Unauthenticated()
    verifier: AdminTokenVerifier = request.app.state.admin_verifier
    identity = await verifier.verify(token)
    ctx = await resolve_admin_context(
        session, identity.user_id, organization_header, settings.viewer_allowed_roles
    )
    organization_id_var.set(ctx.organization_id)
    return ViewerService(session, ctx.org_uuid, page_max=settings.viewer_page_size_max)


def get_storage(request: Request) -> ObjectStorageProvider:
    storage: ObjectStorageProvider | None = getattr(request.app.state, "storage", None)
    if storage is None:
        storage = build_storage_provider(request.app.state.settings)
        request.app.state.storage = storage
    return storage


Viewer = Annotated[ViewerService, Depends(get_viewer)]
Cursor = Annotated[str | None, Query(max_length=512)]
Limit = Annotated[int | None, Query(ge=1)]


@router.get("/patients/{patient_id}/timeline", response_model=TimelinePage)
async def timeline(
    patient_id: str,
    viewer: Viewer,
    session: DbSession,
    date_from: date | None = None,
    date_to: date | None = None,
    modality: ClinicalModality | None = None,
    laterality: Laterality | None = None,
    device: Annotated[str | None, Query(max_length=128)] = None,
    status: ProcessingStatus | None = None,
    cursor: Cursor = None,
    limit: Limit = None,
) -> TimelinePage:
    filters = TimelineFilters(date_from, date_to, modality, laterality, device, status)
    page = await viewer.timeline(patient_id, filters, cursor, limit)
    await session.commit()
    return page


@router.get("/patients/{patient_id}/summary", response_model=PatientSummary)
async def patient_summary(patient_id: str, viewer: Viewer, session: DbSession) -> PatientSummary:
    """Imaging Workspace header + access gate (OCULAR is the authority, not Supabase)."""
    body = await viewer.patient_summary(patient_id)
    await session.commit()
    return body


@router.get("/studies/{study_id}", response_model=StudyDetail)
async def study(study_id: str, viewer: Viewer, session: DbSession) -> StudyDetail:
    body = await viewer.get_study(study_id)
    await session.commit()
    return body


@router.get("/studies/{study_id}/series", response_model=SeriesPage)
async def study_series(
    study_id: str, viewer: Viewer, session: DbSession, cursor: Cursor = None, limit: Limit = None
) -> SeriesPage:
    body = await viewer.list_series(study_id, cursor, limit)
    await session.commit()
    return body


@router.get("/series/{series_id}/instances", response_model=InstancePage)
async def series_instances(
    series_id: str, viewer: Viewer, session: DbSession, cursor: Cursor = None, limit: Limit = None
) -> InstancePage:
    body = await viewer.list_instances(series_id, cursor, limit)
    await session.commit()
    return body


@router.get("/instances/{instance_id}", response_model=InstanceDetail)
async def instance(instance_id: str, viewer: Viewer, session: DbSession) -> InstanceDetail:
    body = await viewer.get_instance(instance_id)
    await session.commit()
    return body


@router.get("/instances/{instance_id}/derivatives", response_model=DerivativeList)
async def instance_derivatives(
    instance_id: str, viewer: Viewer, session: DbSession
) -> DerivativeList:
    body = await viewer.list_derivatives(instance_id)
    await session.commit()
    return body


@router.get("/derivatives/{derivative_id}/access", response_model=DerivativeAccess)
async def derivative_access(
    derivative_id: str,
    viewer: Viewer,
    session: DbSession,
    settings: AppSettings,
    storage: Annotated[ObjectStorageProvider, Depends(get_storage)],
) -> DerivativeAccess:
    body = await viewer.derivative_access(
        derivative_id, storage, settings.viewer_signed_url_ttl_seconds
    )
    await session.commit()
    return body
