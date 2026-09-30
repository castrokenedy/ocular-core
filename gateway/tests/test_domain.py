"""Pure unit tests (no database)."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import (
    extract_bearer_token,
    generate_connector_token,
    hash_token,
    is_well_formed_token,
)
from app.domain.connectors.status import ConnectorStatus, effective_status
from app.domain.errors import InvalidStateTransition
from app.domain.ingestion.idempotency import compute_request_fingerprint, normalize_idempotency_key
from app.domain.ingestion.state_machine import (
    TERMINAL_STATES,
    TRANSITIONS,
    IngestionStatus,
    can_transition,
    ensure_transition,
)

S = IngestionStatus


# ------------------------------------------------------------ state machine


@pytest.mark.parametrize(
    ("src", "dst"),
    [
        ("created", "receiving"),
        ("created", "processing"),  # complete right after create (simulator flow)
        ("receiving", "processing"),
        ("validating", "matching"),
        ("matching", "unmatched"),
        ("processing", "ready"),
        ("ready", "completed"),
        ("unmatched", "processing"),
        ("error", "processing"),  # reprocess
        ("receiving", "error"),
    ],
)
def test_valid_transitions(src: str, dst: str) -> None:
    assert can_transition(src, dst)
    assert ensure_transition(src, dst) == S(dst)


@pytest.mark.parametrize(
    ("src", "dst"),
    [
        ("processing", "processing"),
        ("completed", "processing"),
        ("expired", "processing"),
        ("ready", "processing"),
        ("processing", "created"),
        ("created", "completed"),
        ("duplicate", "processing"),  # legacy/unknown status
        ("created", "bogus"),
    ],
)
def test_invalid_transitions(src: str, dst: str) -> None:
    assert not can_transition(src, dst)
    with pytest.raises(InvalidStateTransition) as exc:
        ensure_transition(src, dst)
    assert exc.value.http_status == 409
    assert exc.value.code == "INVALID_REQUEST"


def test_terminal_states() -> None:
    assert {S.COMPLETED, S.EXPIRED} == TERMINAL_STATES
    for state in TERMINAL_STATES:
        assert not any(can_transition(state, t) for t in S)


def test_every_non_terminal_state_can_fail() -> None:
    for state, targets in TRANSITIONS.items():
        if state not in TERMINAL_STATES and state is not S.ERROR:
            assert S.ERROR in targets, state


# ------------------------------------------------------------ idempotency


def test_fingerprint_is_stable_and_order_independent() -> None:
    a = compute_request_fingerprint("c1", {"x": 1, "m": {"b": 2, "a": 1}})
    b = compute_request_fingerprint("c1", {"m": {"a": 1, "b": 2}, "x": 1})
    assert a == b
    assert a.startswith("v1:")


def test_fingerprint_depends_on_payload_and_connector() -> None:
    base = compute_request_fingerprint("c1", {"x": 1})
    assert base != compute_request_fingerprint("c1", {"x": 2})
    assert base != compute_request_fingerprint("c2", {"x": 1})


@pytest.mark.parametrize(
    ("raw", "expected"),
    [(None, None), ("", None), ("  ", None), (" abc ", "abc"), ("a" * 256, None), ("a\nb", None)],
)
def test_idempotency_key_normalization(raw: str | None, expected: str | None) -> None:
    assert normalize_idempotency_key(raw) == expected


# ------------------------------------------------------------ connector status

NOW = datetime(2026, 9, 29, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("stored", "age", "expected"),
    [
        ("online", 10, ConnectorStatus.ONLINE),
        ("online", 180, ConnectorStatus.ONLINE),
        ("online", 181, ConnectorStatus.DEGRADED),
        ("online", 3600, ConnectorStatus.DEGRADED),
        ("online", 3601, ConnectorStatus.OFFLINE),
        ("offline", 5, ConnectorStatus.ONLINE),  # stored/client status is not trusted
        ("revoked", 5, ConnectorStatus.REVOKED),
        ("disabled", 5, ConnectorStatus.DISABLED),
        ("registered", None, ConnectorStatus.REGISTERED),
    ],
)
def test_effective_status_is_derived_from_last_seen(
    stored: str, age: int | None, expected: ConnectorStatus
) -> None:
    last_seen = None if age is None else NOW - timedelta(seconds=age)
    assert (
        effective_status(
            stored_status=stored,
            last_seen_at=last_seen,
            now=NOW,
            online_window_seconds=180,
            offline_after_seconds=3600,
        )
        == expected
    )


# ------------------------------------------------------------ tokens


def test_token_hash_is_compatible_with_ts_adapter() -> None:
    # gateway-admin: sha256Hex(token) over the UTF-8 bytes of the whole token, lowercase hex.
    token = "oc_live_" + "0f" * 32
    assert hash_token(token) == hashlib.sha256(token.encode()).hexdigest()
    assert len(hash_token(token)) == 64


def test_generated_token_format() -> None:
    issued = generate_connector_token()
    assert issued.plaintext.startswith("oc_live_")
    assert len(issued.plaintext) == len("oc_live_") + 64  # 32 bytes hex, like the TS adapter
    assert issued.token_prefix == issued.plaintext[:14]
    assert issued.token_hash == hash_token(issued.plaintext)
    assert issued.plaintext not in repr(issued)


@pytest.mark.parametrize(
    ("header", "token"),
    [
        ("Bearer abc", "abc"),
        ("bearer abc", "abc"),
        ("  Bearer   abc  ", "abc"),
        ("Bearer", None),
        ("Basic abc", None),
        ("Bearer a b", None),
        (None, None),
    ],
)
def test_extract_bearer(header: str | None, token: str | None) -> None:
    assert extract_bearer_token(header) == token


def test_well_formed_token() -> None:
    assert is_well_formed_token("oc_live_" + "a" * 64, ["oc_live_"])
    assert not is_well_formed_token("oc_live_", ["oc_live_"])
    assert not is_well_formed_token("oc_live_a%b", ["oc_live_"])
    assert not is_well_formed_token("oc_live_" + "a" * 300, ["oc_live_"])
    assert is_well_formed_token("oc_test_abc", ["oc_live_", "oc_test_"])


# ------------------------------------------------------------ config


def test_production_rejects_wildcard_cors() -> None:
    with pytest.raises(ValidationError):
        Settings(
            OCULAR_ENV="production", database_url="postgresql+asyncpg://x/y", cors_allow_origins="*"
        )


def test_production_requires_json_logs() -> None:
    with pytest.raises(ValidationError):
        Settings(
            OCULAR_ENV="production", database_url="postgresql+asyncpg://x/y", log_format="console"
        )


def test_database_url_is_secret() -> None:
    settings = Settings(OCULAR_ENV="test", database_url="postgresql+asyncpg://u:pw@h/db")
    assert "pw" not in repr(settings)
    assert settings.cors_allow_origins == []
