from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


class AuditLogRepository:
    """Audit entries join the caller's transaction. Never pass clinical content."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def record(
        self,
        *,
        organization_id: uuid.UUID,
        action: str,
        entity_type: str | None,
        entity_id: uuid.UUID | None,
        metadata: dict[str, Any],
        user_id: uuid.UUID | None = None,
    ) -> None:
        self._session.add(
            AuditLog(
                organization_id=organization_id,
                user_id=user_id,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                metadata_=metadata,
            )
        )
