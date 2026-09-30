"""Imaging Core read API (user JWT, same admin context as app/api/routes/admin.py).

GET /api/v1/admin/imaging/studies/{study_id}    Study → Series → Instance → storage object

PHI-free output (app/services/imaging_query.py). Another organization's study
is indistinguishable from a missing one (404 NOT_FOUND). No ingestion over HTTP
yet: the write path is DicomIngestionService (CLI today, connector upload later).
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter

from app.api.dependencies import DbSession
from app.api.routes.admin import ERRORS, Admin
from app.domain.errors import NotFound
from app.services.imaging_query import get_study_tree

router = APIRouter(prefix="/api/v1/admin/imaging", tags=["imaging"], responses=ERRORS)


@router.get("/studies/{study_id}")
async def get_study(study_id: str, ctx: Admin, session: DbSession) -> dict[str, Any]:
    try:
        parsed = uuid.UUID(study_id)
    except ValueError:
        raise NotFound() from None
    tree = await get_study_tree(session, ctx.org_uuid, parsed)
    if tree is None:
        raise NotFound()
    body = tree.to_dict()
    await session.commit()
    return body
