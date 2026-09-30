from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx

from tests.conftest import SeededConnector, Seeder
from tests.test_auth import assert_error

HEARTBEAT = "/api/v1/connectors/heartbeat"


async def test_heartbeat_persists_metrics(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    before = datetime.now(UTC)
    response = await client.post(
        HEARTBEAT,
        headers=connector.auth,
        json={
            "version": "0.1.0",
            "queueDepth": 3,
            "diskUsagePercent": 42.5,
            "status": "online",
            "devicesDetected": 2,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["accepted"] is True
    assert body["connectorId"] == connector.connector_id
    assert body["status"] == "online"
    assert datetime.fromisoformat(body["serverTime"]) >= before - timedelta(seconds=1)

    row = (await seed.fetch("SELECT * FROM connectors WHERE id = :id", id=connector.connector_id))[
        0
    ]
    assert row["version"] == "0.1.0"
    assert row["queue_depth"] == 3
    assert row["disk_usage"] == 42.5
    assert row["devices_detected"] == 2
    assert row["last_seen_at"] >= before - timedelta(seconds=1)


async def test_client_reported_status_is_not_trusted(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    response = await client.post(HEARTBEAT, headers=connector.auth, json={"status": "offline"})
    assert response.status_code == 200
    # Effective status is derived from last_seen_at (just now) — not from the payload.
    assert response.json()["status"] == "online"
    row = (
        await seed.fetch("SELECT status FROM connectors WHERE id=:id", id=connector.connector_id)
    )[0]
    assert row["status"] == "online"


async def test_heartbeat_with_empty_body_is_accepted(
    client: httpx.AsyncClient, connector: SeededConnector
) -> None:
    response = await client.post(HEARTBEAT, headers=connector.auth)
    assert response.status_code == 200


async def test_heartbeat_partial_update_keeps_other_fields(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    await client.post(HEARTBEAT, headers=connector.auth, json={"queueDepth": 7, "version": "1.0"})
    await client.post(HEARTBEAT, headers=connector.auth, json={"queueDepth": 1})
    row = (await seed.fetch("SELECT * FROM connectors WHERE id=:id", id=connector.connector_id))[0]
    assert row["queue_depth"] == 1
    assert row["version"] == "1.0"


async def test_heartbeat_rejects_invalid_payload(
    client: httpx.AsyncClient, connector: SeededConnector
) -> None:
    for payload in ({"queueDepth": -1}, {"diskUsagePercent": 150}, {"queueDepth": "many"}):
        response = await client.post(HEARTBEAT, headers=connector.auth, json=payload)
        assert_error(response, 400, "INVALID_REQUEST")
    response = await client.post(
        HEARTBEAT,
        headers={**connector.auth, "Content-Type": "application/json"},
        content=b"{not json",
    )
    assert_error(response, 400, "INVALID_REQUEST")


async def test_heartbeat_rejects_foreign_organization_id(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    other_org = await seed.organization()
    response = await client.post(
        HEARTBEAT, headers=connector.auth, json={"organizationId": other_org, "queueDepth": 99}
    )
    assert_error(response, 403, "INVALID_REQUEST")
    row = (
        await seed.fetch(
            "SELECT queue_depth FROM connectors WHERE id=:id", id=connector.connector_id
        )
    )[0]
    assert row["queue_depth"] is None  # nothing persisted


async def test_heartbeat_accepts_matching_organization_id(
    client: httpx.AsyncClient, connector: SeededConnector
) -> None:
    response = await client.post(
        HEARTBEAT, headers=connector.auth, json={"organizationId": connector.organization_id}
    )
    assert response.status_code == 200


async def test_first_heartbeat_records_connector_online_event(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    await client.post(
        HEARTBEAT,
        headers={**connector.auth, "X-Correlation-ID": "corr-hb-1"},
        json={"queueDepth": 2},
    )
    events = await seed.fetch(
        "SELECT * FROM event_log WHERE aggregate_id=:id", id=connector.connector_id
    )
    assert [e["event_type"] for e in events] == ["connector.online"]
    assert events[0]["correlation_id"] == "corr-hb-1"
    assert str(events[0]["organization_id"]) == connector.organization_id
    assert events[0]["payload"]["first_contact"] is True


async def test_regular_heartbeats_do_not_grow_event_log(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    """Telemetry updates the connector snapshot, not the append-only event log."""
    for depth in range(5):
        response = await client.post(HEARTBEAT, headers=connector.auth, json={"queueDepth": depth})
        assert response.status_code == 200
    events = await seed.fetch("SELECT event_type FROM event_log")
    assert [e["event_type"] for e in events] == ["connector.online"]  # first contact only
    row = (
        await seed.fetch(
            "SELECT queue_depth FROM connectors WHERE id=:id", id=connector.connector_id
        )
    )[0]
    assert row["queue_depth"] == 4


async def test_reconnect_after_gap_and_version_change_are_recorded(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    await client.post(HEARTBEAT, headers=connector.auth, json={"version": "1.0.0"})
    await seed.execute(
        "UPDATE connectors SET last_seen_at = now() - interval '2 hours' WHERE id=:id",
        id=connector.connector_id,
    )
    await client.post(HEARTBEAT, headers=connector.auth, json={"version": "1.1.0"})
    events = await seed.fetch("SELECT event_type, payload FROM event_log ORDER BY occurred_at")
    types = [e["event_type"] for e in events]
    assert types.count("connector.online") == 2
    version = next(e for e in events if e["event_type"] == "connector.version_changed")
    assert version["payload"] == {"previous": "1.0.0", "current": "1.1.0"}
    reconnect = [e for e in events if e["event_type"] == "connector.online"][1]
    assert reconnect["payload"]["first_contact"] is False
    assert reconnect["payload"]["offline_seconds"] >= 7000
