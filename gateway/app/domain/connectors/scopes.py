"""Machine credential scopes.

`connector_credentials.scope` is a text column. It stores a space-separated set
of explicit scopes (OAuth 2.0 style), e.g.
"connector:identify connector:heartbeat ingestion:create".

There is deliberately no wildcard. The single legacy value "ingest" (issued by
the TS adapter) maps to the five connector scopes, and only while
LEGACY_INGEST_SCOPE_ENABLED is true.
"""

from __future__ import annotations

from enum import StrEnum


class Scope(StrEnum):
    CONNECTOR_IDENTIFY = "connector:identify"
    CONNECTOR_HEARTBEAT = "connector:heartbeat"
    INGESTION_CREATE = "ingestion:create"
    INGESTION_READ = "ingestion:read"
    INGESTION_COMPLETE = "ingestion:complete"


LEGACY_INGEST_SCOPE = "ingest"

# Default set for credentials issued by the Python Admin API.
DEFAULT_CONNECTOR_SCOPES: frozenset[Scope] = frozenset(Scope)
_LEGACY_EXPANSION: frozenset[Scope] = frozenset(Scope)
_KNOWN = {s.value: s for s in Scope}


def parse_scopes(raw: str | None, *, legacy_ingest_enabled: bool) -> frozenset[Scope]:
    """Unknown tokens are ignored (never widen access); empty/NULL grants nothing."""
    if not raw:
        return frozenset()
    granted: set[Scope] = set()
    for token in raw.split():
        if token in _KNOWN:
            granted.add(_KNOWN[token])
        elif token == LEGACY_INGEST_SCOPE and legacy_ingest_enabled:
            granted |= _LEGACY_EXPANSION
    return frozenset(granted)


def format_scopes(scopes: frozenset[Scope] | set[Scope]) -> str:
    return " ".join(sorted(s.value for s in scopes))


def validate_requested_scopes(requested: list[str]) -> frozenset[Scope]:
    """For issuance: every requested scope must be known. Raises ValueError."""
    unknown = [s for s in requested if s not in _KNOWN]
    if unknown:
        raise ValueError(f"Unknown scope(s): {', '.join(sorted(unknown))}")
    if not requested:
        raise ValueError("At least one scope is required.")
    return frozenset(_KNOWN[s] for s in requested)
