"""Deterministic proof of the idempotency race protection.

Transaction A inserts a session and does NOT commit. Transaction B issues the
same idempotent insert: PostgreSQL blocks B on the unique index. When A commits,
B's `ON CONFLICT DO NOTHING` yields no row and B reads A's session. A naive
SELECT-then-INSERT would have let both pass the SELECT.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.database import create_sessionmaker
from app.repositories.ingestion_sessions import IngestionSessionRepository
from tests.conftest import SeededConnector


def _values(c: SeededConnector, key: str) -> dict[str, Any]:
    now = datetime.now(UTC)
    return {
        "id": uuid.uuid4(),
        "organization_id": uuid.UUID(c.organization_id),
        "connector_id": uuid.UUID(c.connector_id),
        "status": "created",
        "idempotency_key": key,
        "received_instances": 0,
        "started_at": now,
        "last_activity_at": now,
        "metadata_": {"source": "dicom"},
        "request_fingerprint": "v1:test",
    }


async def test_second_transaction_waits_and_does_not_duplicate(
    db: AsyncEngine, connector: SeededConnector
) -> None:
    factory = create_sessionmaker(db)
    async with factory() as tx_a, factory() as tx_b:
        created_a = await IngestionSessionRepository(tx_a).insert_if_absent(_values(connector, "k"))
        assert created_a is not None  # A inserted, not committed yet

        insert_b = asyncio.create_task(
            IngestionSessionRepository(tx_b).insert_if_absent(_values(connector, "k"))
        )
        await asyncio.sleep(0.5)
        assert not insert_b.done(), "B must be blocked by A's uncommitted row"

        await tx_a.commit()
        created_b = await asyncio.wait_for(insert_b, timeout=10)
        assert created_b is None  # B did not create a duplicate

        existing = await IngestionSessionRepository(tx_b).get_by_idempotency_key(
            uuid.UUID(connector.organization_id), "k"
        )
        assert existing is not None
        assert existing.id == created_a.id
        await tx_b.commit()


async def test_second_transaction_inserts_if_first_rolls_back(
    db: AsyncEngine, connector: SeededConnector
) -> None:
    factory = create_sessionmaker(db)
    async with factory() as tx_a, factory() as tx_b:
        assert await IngestionSessionRepository(tx_a).insert_if_absent(_values(connector, "k2"))
        insert_b = asyncio.create_task(
            IngestionSessionRepository(tx_b).insert_if_absent(_values(connector, "k2"))
        )
        await asyncio.sleep(0.5)
        await tx_a.rollback()  # e.g. A crashed mid-request
        created_b = await asyncio.wait_for(insert_b, timeout=10)
        assert created_b is not None  # the exam is not lost: B's session is created
        await tx_b.commit()
