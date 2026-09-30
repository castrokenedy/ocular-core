from __future__ import annotations

import io
import json
import logging
import uuid
from collections.abc import AsyncIterator, Iterator

import httpx
import pytest
from fastapi import FastAPI

from app.core.logging import JsonFormatter
from app.main import create_app
from tests.conftest import SESSION_BODY, SeededConnector, Seeder, make_settings
from tests.test_auth import assert_error


def is_uuid(value: str) -> bool:
    try:
        uuid.UUID(value)
    except ValueError:
        return False
    return True


async def test_ids_are_generated_when_absent(client: httpx.AsyncClient) -> None:
    response = await client.get("/health/live")
    rid, cid = response.headers["X-Request-ID"], response.headers["X-Correlation-ID"]
    assert is_uuid(rid)
    assert cid == rid  # contract §7: correlation defaults to the request id


async def test_client_ids_are_preserved(client: httpx.AsyncClient) -> None:
    response = await client.get(
        "/health/live", headers={"X-Request-ID": "req-123", "X-Correlation-ID": "corr-abc"}
    )
    assert response.headers["X-Request-ID"] == "req-123"
    assert response.headers["X-Correlation-ID"] == "corr-abc"


async def test_unsafe_client_ids_are_replaced(client: httpx.AsyncClient) -> None:
    response = await client.get(
        "/health/live",
        headers={"X-Request-ID": "bad id\\n{json}", "X-Correlation-ID": "x" * 500},
    )
    assert is_uuid(response.headers["X-Request-ID"])
    assert response.headers["X-Correlation-ID"] == response.headers["X-Request-ID"]


async def test_error_envelope_carries_ids(client: httpx.AsyncClient) -> None:
    response = await client.get(
        "/api/v1/connectors/me", headers={"X-Request-ID": "r-1", "X-Correlation-ID": "c-1"}
    )
    assert_error(response, 401, "CONNECTOR_UNAUTHORIZED")
    assert response.json()["error"] == {
        "code": "CONNECTOR_UNAUTHORIZED",
        "message": "Connector authentication failed.",
        "requestId": "r-1",
        "correlationId": "c-1",
    }
    assert response.headers["X-Request-ID"] == "r-1"


async def test_correlation_id_propagates_to_events_and_jobs(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    corr = {"X-Correlation-ID": "trace-xyz"}
    created = await client.post(
        "/api/v1/ingestion/sessions",
        headers={**connector.auth, **corr, "Idempotency-Key": "k"},
        json=SESSION_BODY,
    )
    sid = created.json()["session"]["id"]
    done = await client.post(
        f"/api/v1/ingestion/sessions/{sid}/complete", headers={**connector.auth, **corr}
    )
    assert done.headers["X-Correlation-ID"] == "trace-xyz"
    events = await seed.fetch("SELECT DISTINCT correlation_id FROM event_log")
    assert events == [{"correlation_id": "trace-xyz"}]
    jobs = await seed.fetch("SELECT correlation_id, metadata FROM processing_jobs")
    assert jobs[0]["correlation_id"] == "trace-xyz"
    assert jobs[0]["metadata"]["correlation_id"] == "trace-xyz"


async def test_unknown_route_uses_error_model(client: httpx.AsyncClient) -> None:
    assert_error(await client.get("/api/v1/nope"), 400, "INVALID_REQUEST")
    assert_error(await client.delete("/api/v1/connectors/me"), 400, "INVALID_REQUEST")


async def test_payload_too_large(client: httpx.AsyncClient, connector: SeededConnector) -> None:
    big = {"metadata": {"blob": "x" * (300 * 1024)}}
    response = await client.post(
        "/api/v1/ingestion/sessions", headers={**connector.auth, "Idempotency-Key": "k"}, json=big
    )
    assert_error(response, 413, "PAYLOAD_TOO_LARGE")


async def test_payload_too_large_without_content_length(
    client: httpx.AsyncClient, connector: SeededConnector
) -> None:
    async def chunks() -> AsyncIterator[bytes]:
        yield b'{"metadata": {"blob": "'
        for _ in range(40):
            yield b"x" * 10_000
        yield b'"}}'

    response = await client.post(
        "/api/v1/ingestion/sessions",
        headers={**connector.auth, "Idempotency-Key": "k", "Content-Type": "application/json"},
        content=chunks(),
    )
    assert_error(response, 413, "PAYLOAD_TOO_LARGE")


@pytest.fixture
async def failing_client(database_url: str) -> AsyncIterator[httpx.AsyncClient]:
    app: FastAPI = create_app(make_settings(database_url))

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret internal detail: password=hunter2")

    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://gateway.test") as c:
            yield c


async def test_unexpected_error_is_500_without_stack_trace(
    failing_client: httpx.AsyncClient,
) -> None:
    response = await failing_client.get("/boom", headers={"X-Request-ID": "r-boom"})
    assert_error(response, 500, "INTERNAL_ERROR")
    assert response.json()["error"]["requestId"] == "r-boom"
    assert response.headers["X-Request-ID"] == "r-boom"
    assert "hunter2" not in response.text
    assert "Traceback" not in response.text


@pytest.fixture
def captured_logs() -> Iterator[io.StringIO]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    previous_level = root.level
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    yield stream
    root.removeHandler(handler)
    root.setLevel(previous_level)


async def test_logs_are_structured_and_never_contain_the_token(
    client: httpx.AsyncClient, connector: SeededConnector, captured_logs: io.StringIO
) -> None:
    await client.post(
        "/api/v1/connectors/heartbeat",
        headers={**connector.auth, "X-Correlation-ID": "log-corr"},
        json={"queueDepth": 1},
    )
    await client.get(
        "/api/v1/connectors/me", headers={"Authorization": "Bearer oc_live_" + "b" * 64}
    )
    lines = [json.loads(line) for line in captured_logs.getvalue().splitlines() if line.strip()]
    assert lines, "expected log output"
    text = captured_logs.getvalue()
    assert connector.token not in text
    assert "b" * 64 not in text
    assert "Bearer" not in text

    heartbeat = next(line for line in lines if line.get("event") == "connector.heartbeat")
    for key in ("timestamp", "level", "service", "environment", "request_id", "correlation_id"):
        assert key in heartbeat
    assert heartbeat["correlation_id"] == "log-corr"
    assert heartbeat["connector_id"] == connector.connector_id
    assert heartbeat["organization_id"] == connector.organization_id
    access = [line for line in lines if line.get("event") == "http.request"]
    assert {line["status_code"] for line in access} == {200, 401}


def test_redaction_of_sensitive_extra_fields() -> None:
    record = logging.LogRecord("t", logging.INFO, __file__, 1, "x", None, None)
    record.event = "test"
    record.authorization = "Bearer oc_live_secret"
    record.token = "oc_live_secret"
    out = JsonFormatter().format(record)
    assert "oc_live_secret" not in out
    assert json.loads(out)["authorization"] == "[REDACTED]"


async def test_cors_uses_explicit_allowlist(database_url: str) -> None:
    app = create_app(make_settings(database_url, cors_allow_origins="https://admin.ocular.test"))
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://gateway.test") as c:
            allowed = await c.options(
                "/api/v1/connectors/me",
                headers={
                    "Origin": "https://admin.ocular.test",
                    "Access-Control-Request-Method": "GET",
                    "Access-Control-Request-Headers": "authorization,x-correlation-id",
                },
            )
            denied = await c.get("/health/live", headers={"Origin": "https://evil.test"})
    assert allowed.headers["access-control-allow-origin"] == "https://admin.ocular.test"
    assert "access-control-allow-origin" not in denied.headers
