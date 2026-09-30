"""Structured JSON logging.

Every record carries: timestamp, level, service, environment, request_id,
correlation_id, connector_id, organization_id, event.

Never log: tokens, Authorization headers, images, DICOM content, clinical data.
A redaction filter drops sensitive keys defensively even if a caller passes them.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any, TextIO

from app.core.context import (
    connector_id_var,
    correlation_id_var,
    organization_id_var,
    request_id_var,
)

_SENSITIVE_KEYS = frozenset(
    {
        "authorization",
        "token",
        "connector_token",
        "bearer",
        "password",
        "secret",
        "database_url",
        "dsn",
        "token_hash",
        "patient",
        "patient_id",
        "patient_name",
        "patient_birth_date",
        "patient_sex",
        "birth_date",
        "accession_number",
        "issuer_of_patient_id",
        "study_description",
        "series_description",
        "dataset",
        "pixel_data",
        "dicom",
        "image",
    }
)

# Attributes present on every LogRecord — anything else came from `extra=`.
_RESERVED = frozenset(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {
    "message",
    "asctime",
    "taskName",
    "color_message",  # uvicorn's ANSI-colored duplicate of the message
}

_service = "ocular-gateway"
_environment = "unknown"


def _extra_fields(record: logging.LogRecord) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for key, value in record.__dict__.items():
        if key in _RESERVED or key.startswith("_"):
            continue
        if key.lower() in _SENSITIVE_KEYS:
            fields[key] = "[REDACTED]"
            continue
        fields[key] = value
    return fields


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
            "request_id": request_id_var.get(),
            "correlation_id": correlation_id_var.get(),
            "connector_id": connector_id_var.get(),
            "organization_id": organization_id_var.get(),
            "event": getattr(record, "event", None) or record.getMessage(),
        }
        message = record.getMessage()
        if message and message != payload["event"]:
            payload["message"] = message
        payload.update({k: v for k, v in _extra_fields(record).items() if k != "event"})
        if record.exc_info and record.exc_info[0] is not None:
            payload["exc_type"] = record.exc_info[0].__name__
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps({k: v for k, v in payload.items() if v is not None}, default=str)


class ConsoleFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        extras = " ".join(f"{k}={v}" for k, v in _extra_fields(record).items() if k != "event")
        base = (
            f"{datetime.fromtimestamp(record.created, UTC):%H:%M:%S} {record.levelname:<7} "
            f"[{request_id_var.get() or '-'}] {getattr(record, 'event', record.getMessage())}"
        )
        text = f"{base} {extras}".rstrip()
        if record.exc_info and record.exc_info[0] is not None:
            text += "\n" + self.formatException(record.exc_info)
        return text


def configure_logging(
    *, service: str, environment: str, level: str, fmt: str, stream: TextIO | None = None
) -> None:
    """`stream` defaults to stdout (containers); CLIs pass stderr to keep stdout for results."""
    global _service, _environment
    _service, _environment = service, environment

    handler = logging.StreamHandler(stream or sys.stdout)
    handler.setFormatter(JsonFormatter() if fmt == "json" else ConsoleFormatter())

    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)

    # Route uvicorn through our formatter; access logs are emitted by our own
    # middleware (with request/correlation ids), so uvicorn's are disabled.
    for name in ("uvicorn", "uvicorn.error"):
        lg = logging.getLogger(name)
        lg.handlers.clear()
        lg.propagate = True
    access = logging.getLogger("uvicorn.access")
    access.handlers.clear()
    access.propagate = False
    access.disabled = True

    # pydicom logs offending attribute VALUES (PHI) — never let it reach our handlers.
    pydicom_logger = logging.getLogger("pydicom")
    pydicom_logger.handlers[:] = [logging.NullHandler()]
    pydicom_logger.propagate = False

    # SQLAlchemy echo would print bound parameters — keep it quiet.
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
