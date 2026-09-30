"""Per-request context propagated through contextvars (async-safe).

Everything that must be traceable (logs, event_log, processing_jobs) reads the
request/correlation ids and tenant context from here instead of threading them
through every call signature.
"""

from __future__ import annotations

import re
import uuid
from contextvars import ContextVar
from dataclasses import dataclass

# Client-supplied ids are accepted only if they look like ids; anything else is
# replaced to prevent log injection / unbounded header values.
_SAFE_ID = re.compile(r"^[A-Za-z0-9._:\-]{1,128}$")

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
correlation_id_var: ContextVar[str | None] = ContextVar("correlation_id", default=None)
connector_id_var: ContextVar[str | None] = ContextVar("connector_id", default=None)
organization_id_var: ContextVar[str | None] = ContextVar("organization_id", default=None)


def new_id() -> str:
    return str(uuid.uuid4())


def sanitize_incoming_id(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value if _SAFE_ID.match(value) else None


@dataclass(frozen=True, slots=True)
class RequestIds:
    request_id: str
    correlation_id: str


def resolve_request_ids(
    incoming_request_id: str | None, incoming_correlation_id: str | None
) -> RequestIds:
    """Contract §7: preserve valid client ids; otherwise generate.

    Correlation id defaults to the request id when the client sends none.
    """
    request_id = sanitize_incoming_id(incoming_request_id) or new_id()
    correlation_id = sanitize_incoming_id(incoming_correlation_id) or request_id
    return RequestIds(request_id=request_id, correlation_id=correlation_id)


def current_request_id() -> str:
    return request_id_var.get() or ""


def current_correlation_id() -> str:
    return correlation_id_var.get() or ""
