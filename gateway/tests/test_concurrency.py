"""Concurrency guarantees that must hold in production (multiple Gateway tasks).

Requests are fired concurrently on the event loop; each uses its own pooled DB
connection/transaction, so PostgreSQL arbitrates exactly as it would across
several ECS tasks.
"""

from __future__ import annotations

import asyncio

import httpx

from tests.conftest import SESSION_BODY, SeededConnector, Seeder

SESSIONS = "/api/v1/ingestion/sessions"
PARALLEL = 20


async def test_concurrent_creates_with_same_key_yield_one_session(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    hdrs = {**connector.auth, "Idempotency-Key": "race-key"}
    responses = await asyncio.gather(
        *(client.post(SESSIONS, headers=hdrs, json=SESSION_BODY) for _ in range(PARALLEL))
    )

    statuses = sorted(r.status_code for r in responses)
    assert statuses == [200] * (PARALLEL - 1) + [201], [r.text for r in responses]
    ids = {r.json()["session"]["id"] for r in responses}
    assert len(ids) == 1
    rows = await seed.fetch(
        "SELECT count(*) AS n FROM ingestion_sessions WHERE idempotency_key='race-key'"
    )
    assert rows[0]["n"] == 1
    created_events = await seed.fetch(
        "SELECT count(*) AS n FROM event_log WHERE event_type='ingestion.session.created'"
    )
    assert created_events[0]["n"] == 1


async def test_concurrent_conflicting_payloads_never_create_two_sessions(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    hdrs = {**connector.auth, "Idempotency-Key": "race-conflict"}
    bodies = [{**SESSION_BODY, "expectedInstances": 1 if i % 2 else 2} for i in range(PARALLEL)]
    responses = await asyncio.gather(*(client.post(SESSIONS, headers=hdrs, json=b) for b in bodies))
    codes = [r.status_code for r in responses]
    assert codes.count(201) == 1
    assert set(codes) <= {200, 201, 409}
    assert all(
        r.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
        for r in responses
        if r.status_code == 409
    )
    rows = await seed.fetch("SELECT count(*) AS n FROM ingestion_sessions")
    assert rows[0]["n"] == 1


async def test_concurrent_completes_create_exactly_one_job(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    created = await client.post(
        SESSIONS, headers={**connector.auth, "Idempotency-Key": "k"}, json=SESSION_BODY
    )
    url = f"{SESSIONS}/{created.json()['session']['id']}/complete"
    responses = await asyncio.gather(
        *(client.post(url, headers=connector.auth) for _ in range(PARALLEL))
    )
    assert {r.status_code for r in responses} == {202}, [r.text for r in responses]
    bodies = [r.json() for r in responses]
    assert len({b["processingJobId"] for b in bodies}) == 1  # everyone sees THE job
    assert sorted(b["duplicated"] for b in bodies) == [False] + [True] * (PARALLEL - 1)
    jobs = await seed.fetch("SELECT count(*) AS n FROM processing_jobs")
    assert jobs[0]["n"] == 1
    changes = await seed.fetch(
        "SELECT count(*) AS n FROM event_log WHERE event_type='ingestion.session.status_changed'"
    )
    assert changes[0]["n"] == 1  # one effective change
