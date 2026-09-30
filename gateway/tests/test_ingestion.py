from __future__ import annotations

import uuid

import httpx
import pytest

from tests.conftest import SESSION_BODY, SeededConnector, Seeder
from tests.test_auth import assert_error

SESSIONS = "/api/v1/ingestion/sessions"


def headers(c: SeededConnector, key: str | None = "idem-1", **extra: str) -> dict[str, str]:
    h = {**c.auth, **extra}
    if key is not None:
        h["Idempotency-Key"] = key
    return h


async def create(client: httpx.AsyncClient, c: SeededConnector, key: str = "idem-1") -> dict:
    response = await client.post(SESSIONS, headers=headers(c, key), json=SESSION_BODY)
    assert response.status_code == 201, response.text
    return response.json()["session"]


# ---------------------------------------------------------------- creation


async def test_create_session(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    response = await client.post(SESSIONS, headers=headers(connector), json=SESSION_BODY)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["duplicated"] is False
    session = body["session"]
    assert session["status"] == "created"
    assert session["idempotency_key"] == "idem-1"
    assert session["organization_id"] == connector.organization_id
    assert session["connector_id"] == connector.connector_id
    assert session["study_instance_uid"] == SESSION_BODY["studyInstanceUID"]
    assert session["expected_instances"] == 128
    assert session["received_instances"] == 0
    assert session["metadata"] == {"modality": "OCT", "source": "dicom"}
    assert "request_fingerprint" not in session  # internal column is not exposed
    assert set(session) >= {
        "id", "device_id", "started_at", "last_activity_at", "completed_at",
        "error_code", "error_message", "created_at", "updated_at",
    }  # fmt: skip

    events = await seed.fetch(
        "SELECT event_type FROM event_log WHERE aggregate_id = :id", id=session["id"]
    )
    assert [e["event_type"] for e in events] == ["ingestion.session.created"]
    audits = await seed.fetch(
        "SELECT action FROM audit_logs WHERE entity_id = :id", id=session["id"]
    )
    assert [a["action"] for a in audits] == ["ingestion.session.created"]


async def test_create_session_accepts_minimal_body(
    client: httpx.AsyncClient, connector: SeededConnector
) -> None:
    response = await client.post(SESSIONS, headers=headers(connector))
    assert response.status_code == 201
    assert response.json()["session"]["metadata"] == {"source": "dicom"}


async def test_create_session_requires_idempotency_key(
    client: httpx.AsyncClient, connector: SeededConnector
) -> None:
    for key in (None, "", "   "):
        response = await client.post(SESSIONS, headers=headers(connector, key), json=SESSION_BODY)
        assert_error(response, 400, "INVALID_REQUEST")
        assert "Idempotency-Key" in response.json()["error"]["message"]


@pytest.mark.parametrize(
    "payload",
    [
        {"source": "ftp"},
        {"expectedInstances": -1},
        {"studyInstanceUID": "not a uid"},
        {"studyInstanceUID": "1." + "2" * 70},
        {"metadata": "x"},
    ],
)
async def test_create_session_rejects_invalid_payload(
    client: httpx.AsyncClient, connector: SeededConnector, payload: dict
) -> None:
    response = await client.post(SESSIONS, headers=headers(connector), json=payload)
    assert_error(response, 400, "INVALID_REQUEST")


async def test_create_session_rejects_foreign_organization_id(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    other_org = await seed.organization()
    for field in ("organizationId", "organization_id"):
        response = await client.post(
            SESSIONS, headers=headers(connector), json={**SESSION_BODY, field: other_org}
        )
        assert_error(response, 403, "INVALID_REQUEST")
    assert await seed.fetch("SELECT id FROM ingestion_sessions") == []


# ---------------------------------------------------------------- idempotency


async def test_idempotent_retry_returns_same_session(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    first = await create(client, connector)
    retry = await client.post(SESSIONS, headers=headers(connector), json=SESSION_BODY)
    assert retry.status_code == 200
    assert retry.json()["duplicated"] is True
    assert retry.json()["session"]["id"] == first["id"]
    rows = await seed.fetch("SELECT count(*) AS n FROM ingestion_sessions")
    assert rows[0]["n"] == 1
    dup_events = await seed.fetch(
        "SELECT * FROM event_log WHERE event_type = 'ingestion.session.duplicate'"
    )
    assert len(dup_events) == 1


async def test_idempotent_retry_is_insensitive_to_key_order_and_whitespace(
    client: httpx.AsyncClient, connector: SeededConnector
) -> None:
    first = await create(client, connector)
    reordered = {
        "metadata": {"modality": "OCT"},
        "source": "dicom",
        "expectedInstances": 128,
        "studyInstanceUID": f"  {SESSION_BODY['studyInstanceUID']}  ",
    }
    retry = await client.post(SESSIONS, headers=headers(connector), json=reordered)
    assert retry.status_code == 200
    assert retry.json()["session"]["id"] == first["id"]


async def test_idempotency_conflict_on_different_payload(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    await create(client, connector)
    response = await client.post(
        SESSIONS,
        headers=headers(connector),
        json={**SESSION_BODY, "studyInstanceUID": "1.2.3.4.5"},
    )
    assert_error(response, 409, "IDEMPOTENCY_CONFLICT")
    rows = await seed.fetch("SELECT study_instance_uid FROM ingestion_sessions")
    assert rows == [{"study_instance_uid": SESSION_BODY["studyInstanceUID"]}]


async def test_idempotency_conflict_when_other_connector_reuses_key(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    await create(client, connector)
    sibling = await seed.connector(connector.organization_id, name="Outro connector")
    response = await client.post(SESSIONS, headers=headers(sibling), json=SESSION_BODY)
    assert_error(response, 409, "IDEMPOTENCY_CONFLICT")


async def test_legacy_session_without_fingerprint_is_returned(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    """Sessions created by the TS adapter have no fingerprint: replay returns them (200)."""
    first = await create(client, connector)
    await seed.execute("UPDATE ingestion_sessions SET request_fingerprint = NULL")
    response = await client.post(
        SESSIONS, headers=headers(connector), json={**SESSION_BODY, "expectedInstances": 1}
    )
    assert response.status_code == 200
    assert response.json()["session"]["id"] == first["id"]


async def test_same_key_in_different_organizations_is_independent(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    other = await seed.connector()
    a = await create(client, connector, "shared-key")
    b = await create(client, other, "shared-key")
    assert a["id"] != b["id"]
    assert b["organization_id"] == other.organization_id


# ---------------------------------------------------------------- read


async def test_get_session(client: httpx.AsyncClient, connector: SeededConnector) -> None:
    created = await create(client, connector)
    response = await client.get(f"{SESSIONS}/{created['id']}", headers=connector.auth)
    assert response.status_code == 200
    assert response.json() == {"session": created}


async def test_get_unknown_or_malformed_session_is_not_found(
    client: httpx.AsyncClient, connector: SeededConnector
) -> None:
    for sid in (str(uuid.uuid4()), "not-a-uuid", "1"):
        response = await client.get(f"{SESSIONS}/{sid}", headers=connector.auth)
        assert_error(response, 404, "SESSION_NOT_FOUND")


async def test_cross_tenant_session_read_is_indistinguishable_from_missing(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    intruder = await seed.connector()
    victim_session = await create(client, connector)

    foreign = await client.get(f"{SESSIONS}/{victim_session['id']}", headers=intruder.auth)
    missing = await client.get(f"{SESSIONS}/{uuid.uuid4()}", headers=intruder.auth)

    assert_error(foreign, 404, "SESSION_NOT_FOUND")
    assert foreign.json()["error"]["message"] == missing.json()["error"]["message"]
    assert connector.organization_id not in foreign.text


# ---------------------------------------------------------------- complete


async def test_complete_session_enqueues_processing_job(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    created = await create(client, connector)
    response = await client.post(
        f"{SESSIONS}/{created['id']}/complete",
        headers={**connector.auth, "X-Correlation-ID": "corr-complete-1"},
    )
    assert response.status_code == 202, response.text
    body = response.json()
    assert body["accepted"] is True
    assert body["sessionId"] == created["id"]
    assert body["status"] == "processing"
    job_id = body["processingJobId"]

    session_row = (
        await seed.fetch("SELECT * FROM ingestion_sessions WHERE id=:id", id=created["id"])
    )[0]
    assert session_row["status"] == "processing"
    assert session_row["updated_at"] is not None

    job = (await seed.fetch("SELECT * FROM processing_jobs WHERE id=:id", id=job_id))[0]
    assert job["type"] == "dicom_validation"
    assert job["status"] == "queued"
    assert job["attempts"] == 0
    assert job["max_attempts"] == 5
    assert job["priority"] == 0
    assert job["entity_type"] == "ingestion_session"
    assert str(job["entity_id"]) == created["id"]
    assert str(job["organization_id"]) == connector.organization_id
    assert job["correlation_id"] == "corr-complete-1"
    assert job["metadata"]["correlation_id"] == "corr-complete-1"
    assert job["metadata"]["connector_id"] == connector.connector_id

    events = await seed.fetch(
        "SELECT event_type, correlation_id FROM event_log WHERE correlation_id='corr-complete-1' "
        "ORDER BY event_type"
    )
    assert [e["event_type"] for e in events] == [
        "ingestion.session.status_changed",
        "processing.job.created",
    ]
    audits = await seed.fetch(
        "SELECT metadata FROM audit_logs WHERE action='ingestion.session.completed'"
    )
    assert audits[0]["metadata"]["processing_job_id"] == job_id


async def test_complete_retry_replays_the_same_result(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    """Lost-ACK retry: same outcome, same job, no second job, no new events."""
    created = await create(client, connector)
    url = f"{SESSIONS}/{created['id']}/complete"
    first = await client.post(url, headers=connector.auth)
    assert first.status_code == 202
    assert first.json()["duplicated"] is False
    events_before = await seed.fetch("SELECT count(*) AS n FROM event_log")

    second = await client.post(url, headers=connector.auth)
    assert second.status_code == 202
    assert second.json() == {**first.json(), "duplicated": True}
    jobs = await seed.fetch("SELECT count(*) AS n FROM processing_jobs")
    assert jobs[0]["n"] == 1
    assert await seed.fetch("SELECT count(*) AS n FROM event_log") == events_before


@pytest.mark.parametrize("terminal", ["completed", "expired", "ready"])
async def test_complete_from_non_eligible_state_is_409(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder, terminal: str
) -> None:
    created = await create(client, connector)
    await seed.execute(
        "UPDATE ingestion_sessions SET status=:s WHERE id=:id", s=terminal, id=created["id"]
    )
    response = await client.post(f"{SESSIONS}/{created['id']}/complete", headers=connector.auth)
    assert_error(response, 409, "INVALID_REQUEST")
    assert await seed.fetch("SELECT id FROM processing_jobs") == []


async def test_complete_cross_tenant_is_not_found_and_changes_nothing(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    intruder = await seed.connector()
    created = await create(client, connector)
    response = await client.post(f"{SESSIONS}/{created['id']}/complete", headers=intruder.auth)
    assert_error(response, 404, "SESSION_NOT_FOUND")
    row = (
        await seed.fetch("SELECT status FROM ingestion_sessions WHERE id=:id", id=created["id"])
    )[0]
    assert row["status"] == "created"
    assert await seed.fetch("SELECT id FROM processing_jobs") == []


async def test_complete_unknown_session_is_not_found(
    client: httpx.AsyncClient, connector: SeededConnector
) -> None:
    response = await client.post(f"{SESSIONS}/{uuid.uuid4()}/complete", headers=connector.auth)
    assert_error(response, 404, "SESSION_NOT_FOUND")
