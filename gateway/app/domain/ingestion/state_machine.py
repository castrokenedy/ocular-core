"""Ingestion session state machine — the single source of truth for transitions.

Routes and services never compare statuses directly; they call
`ensure_transition` / `can_transition`.

The contract diagram (GATEWAY_API_CONTRACT.md §6) is a summary; the concrete
transition table below is the one enforced by the temporary TypeScript adapter
(INGESTION_TRANSITIONS), preserved verbatim for migration compatibility.
See docs/API_COMPATIBILITY.md ("state machine").
"""

from __future__ import annotations

from enum import StrEnum
from types import MappingProxyType

from app.domain.errors import InvalidStateTransition


class IngestionStatus(StrEnum):
    CREATED = "created"
    RECEIVING = "receiving"
    VALIDATING = "validating"
    MATCHING = "matching"
    PROCESSING = "processing"
    READY = "ready"
    UNMATCHED = "unmatched"
    ERROR = "error"
    COMPLETED = "completed"
    EXPIRED = "expired"


S = IngestionStatus

TRANSITIONS: MappingProxyType[IngestionStatus, frozenset[IngestionStatus]] = MappingProxyType(
    {
        S.CREATED: frozenset(
            {S.RECEIVING, S.VALIDATING, S.MATCHING, S.PROCESSING, S.ERROR, S.EXPIRED}
        ),
        S.RECEIVING: frozenset({S.VALIDATING, S.MATCHING, S.PROCESSING, S.ERROR, S.EXPIRED}),
        S.VALIDATING: frozenset({S.MATCHING, S.PROCESSING, S.ERROR, S.EXPIRED}),
        S.MATCHING: frozenset({S.PROCESSING, S.UNMATCHED, S.ERROR, S.EXPIRED}),
        S.PROCESSING: frozenset({S.READY, S.COMPLETED, S.UNMATCHED, S.ERROR}),
        S.READY: frozenset({S.COMPLETED, S.ERROR}),
        S.UNMATCHED: frozenset({S.PROCESSING, S.COMPLETED, S.ERROR}),
        S.ERROR: frozenset({S.PROCESSING, S.EXPIRED}),
        S.COMPLETED: frozenset(),
        S.EXPIRED: frozenset(),
    }
)

TERMINAL_STATES: frozenset[IngestionStatus] = frozenset(
    status for status, targets in TRANSITIONS.items() if not targets
)


def _parse(status: str) -> IngestionStatus | None:
    try:
        return IngestionStatus(status)
    except ValueError:
        return None


def can_transition(current: str, target: str) -> bool:
    """Unknown statuses (e.g. legacy rows) can never transition."""
    src, dst = _parse(current), _parse(target)
    if src is None or dst is None:
        return False
    return dst in TRANSITIONS[src]


def ensure_transition(current: str, target: str) -> IngestionStatus:
    if not can_transition(current, target):
        raise InvalidStateTransition(current, target)
    return IngestionStatus(target)


def is_terminal(status: str) -> bool:
    parsed = _parse(status)
    return parsed is not None and parsed in TERMINAL_STATES
