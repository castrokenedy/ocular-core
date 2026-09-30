"""Idempotent `complete` beyond the simple retry (see also test_concurrency.py)."""

from __future__ import annotations

import httpx
import pytest

from tests.conftest import SESSION_BODY, SeededConnector, Seeder
from tests.test_auth import assert_error

SESSIONS = "/api/v1/ingestion/sessions"


async def _create(client: httpx.AsyncClient, c: SeededConnector) -> str:
    r = await client.post(SESSIONS, headers={**c.auth, "Idempotency-Key": "k"}, json=SESSION_BODY)
    assert r.status_code == 201
    return str(r.json()["session"]["id"])


@pytest.mark.parametrize("later_status", ["ready", "completed", "error", "unmatched"])
async def test_retry_after_worker_progress_replays_without_new_job(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder, later_status: str
) -> None:
    """ACK lost, worker already moved the session on: the retry must NOT re-trigger
    processing (error/unmatched → processing would be a valid transition)."""
    sid = await _create(client, connector)
    first = await client.post(f"{SESSIONS}/{sid}/complete", headers=connector.auth)
    await seed.execute(
        "UPDATE ingestion_sessions SET status=:s WHERE id=:id", s=later_status, id=sid
    )
    retry = await client.post(f"{SESSIONS}/{sid}/complete", headers=connector.auth)
    assert retry.status_code == 202
    body = retry.json()
    assert body["processingJobId"] == first.json()["processingJobId"]
    assert body["status"] == later_status  # current status, not a fabricated one
    assert body["duplicated"] is True
    assert (await seed.fetch("SELECT count(*) AS n FROM processing_jobs"))[0]["n"] == 1


async def test_legacy_processing_session_without_job_is_repaired(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    """The TS adapter could leave `processing` without a job: never lose the exam."""
    sid = await _create(client, connector)
    await seed.execute("UPDATE ingestion_sessions SET status='processing' WHERE id=:id", id=sid)
    response = await client.post(f"{SESSIONS}/{sid}/complete", headers=connector.auth)
    assert response.status_code == 202
    assert response.json()["duplicated"] is False
    jobs = await seed.fetch("SELECT entity_id FROM processing_jobs")
    assert [str(j["entity_id"]) for j in jobs] == [sid]
    audit = await seed.fetch(
        "SELECT metadata FROM audit_logs WHERE entity_id=:id AND "
        "action='ingestion.session.completed'",
        id=sid,
    )
    assert audit[0]["metadata"]["repaired_missing_job"] is True


@pytest.mark.parametrize("status", ["completed", "expired", "ready"])
async def test_genuinely_invalid_states_are_not_masked(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder, status: str
) -> None:
    sid = await _create(client, connector)
    await seed.execute("UPDATE ingestion_sessions SET status=:s WHERE id=:id", s=status, id=sid)
    response = await client.post(f"{SESSIONS}/{sid}/complete", headers=connector.auth)
    assert_error(response, 409, "INVALID_REQUEST")
    assert await seed.fetch("SELECT id FROM processing_jobs") == []


async def test_replay_is_tenant_scoped(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    sid = await _create(client, connector)
    assert (
        await client.post(f"{SESSIONS}/{sid}/complete", headers=connector.auth)
    ).status_code == 202
    intruder = await seed.connector()
    response = await client.post(f"{SESSIONS}/{sid}/complete", headers=intruder.auth)
    assert_error(response, 404, "SESSION_NOT_FOUND")
