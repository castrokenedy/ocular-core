"""Structured JSON logs for the connector.

Never logged: PatientName/PatientID/BirthDate or any dataset content, the
connector token or Authorization header. Allowed: internal item ids, UIDs,
SHA-256, state, attempt, AE titles, correlation id.

pynetdicom and pydicom are detached from the application handlers: at DEBUG
pynetdicom dumps DIMSE messages and pydicom logs offending element VALUES.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any, TextIO

_SENSITIVE = frozenset(
    {
        "authorization", "token", "connector_token", "bearer", "password", "secret",
        "patient", "patient_id", "patient_name", "patient_birth_date", "birth_date",
        "patient_sex", "accession_number", "dataset", "pixel_data", "dicom", "body",
    }
)  # fmt: skip
_RESERVED = frozenset(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {
    "message",
    "asctime",
    "taskName",
}
_identity: dict[str, str | None] = {"connector_id": None, "organization_id": None}
_service = "ocular-connector"
_environment = "unknown"


def set_identity(*, connector_id: str | None, organization_id: str | None) -> None:
    """Attached to every record once the Gateway told us who we are."""
    _identity["connector_id"] = connector_id
    _identity["organization_id"] = organization_id


def _extras(record: logging.LogRecord) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in record.__dict__.items():
        if key in _RESERVED or key.startswith("_"):
            continue
        out[key] = "[REDACTED]" if key.lower() in _SENSITIVE else value
    return out


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(
                timespec="milliseconds"
            ),
            "level": record.levelname.lower(),
            "service": _service,
            "environment": _environment,
            "logger": record.name,
            **_identity,
            "event": getattr(record, "event", None) or record.getMessage(),
        }
        payload.update({k: v for k, v in _extras(record).items() if k != "event"})
        if record.exc_info and record.exc_info[0] is not None:
            payload["exc_type"] = record.exc_info[0].__name__
        return json.dumps({k: v for k, v in payload.items() if v is not None}, default=str)


class ConsoleFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        extras = " ".join(f"{k}={v}" for k, v in _extras(record).items() if k != "event")
        event = getattr(record, "event", None) or record.getMessage()
        return f"{datetime.fromtimestamp(record.created, UTC):%H:%M:%S} {record.levelname:<7} {event} {extras}".rstrip()  # noqa: E501


def isolate_third_party_loggers() -> None:
    for name in ("pynetdicom", "pydicom"):
        lg = logging.getLogger(name)
        lg.handlers[:] = [logging.NullHandler()]
        lg.propagate = False
        lg.setLevel(logging.WARNING)


def configure_logging(
    *, service: str, environment: str, level: str, fmt: str, stream: TextIO | None = None
) -> None:
    global _service, _environment
    _service, _environment = service, environment
    handler = logging.StreamHandler(stream or sys.stdout)
    handler.setFormatter(JsonFormatter() if fmt == "json" else ConsoleFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    isolate_third_party_loggers()
    logging.getLogger("httpx").setLevel(logging.WARNING)  # would log full URLs per request
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
