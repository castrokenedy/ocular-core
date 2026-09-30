"""Error envelope (contract §8) and exception → response mapping.

    { "error": { "code", "message", "requestId", "correlationId" } }

Internal details (stack traces, SQL, DSNs) are logged server-side only.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.context import current_correlation_id, current_request_id
from app.core.logging import get_logger
from app.domain.errors import (
    DatabaseUnavailable,
    ErrorCode,
    GatewayError,
    InternalError,
    InvalidRequest,
    PayloadTooLarge,
)

logger = get_logger(__name__)


def error_body(code: str, message: str) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "requestId": current_request_id(),
            "correlationId": current_correlation_id(),
        }
    }


def error_response(exc: GatewayError) -> JSONResponse:
    return JSONResponse(status_code=exc.http_status, content=error_body(exc.code, exc.message))


def error_bytes(exc: GatewayError) -> bytes:
    return json.dumps(error_body(exc.code, exc.message)).encode("utf-8")


def _validation_message(exc: RequestValidationError) -> str:
    # Name the offending field, never echo the submitted value (may be clinical).
    for err in exc.errors():
        if err.get("type") == "json_invalid":
            return "Request body is not valid JSON."
        loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path", "header")]
        if loc:
            return f"Invalid field '{'.'.join(loc)}'."
        if err.get("type") in {"model_attributes_type", "dict_type"}:
            return "Request body must be a JSON object."
    return InvalidRequest.default_message


async def _gateway_error_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, GatewayError)  # noqa: S101 - registered for GatewayError only
    if exc.http_status >= 500:
        logger.error("gateway.error", extra={"event": "gateway.error", "code": exc.code})
    else:
        logger.info("gateway.rejected", extra={"event": "gateway.rejected", "code": exc.code})
    return error_response(exc)


async def _validation_error_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    return error_response(InvalidRequest(_validation_message(exc)))


async def _http_exception_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)  # noqa: S101
    if exc.status_code == 413:
        return error_response(PayloadTooLarge())
    if exc.status_code in (404, 405):
        # Contract §8: invalid route → INVALID_REQUEST (400), as in the TS adapter.
        return error_response(InvalidRequest("Unknown route."))
    if exc.status_code == 400:
        # e.g. FastAPI "There was an error parsing the body".
        return error_response(InvalidRequest())
    return error_response(InternalError())


async def _database_error_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "database.unavailable",
        extra={"event": "database.unavailable", "exc_type": type(exc).__name__},
    )
    return error_response(DatabaseUnavailable())


DATABASE_EXCEPTIONS: tuple[type[Exception], ...] = (
    OperationalError,
    InterfaceError,
    PoolTimeoutError,
    TimeoutError,
    ConnectionError,
    OSError,
)


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(GatewayError, _gateway_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    for exc_type in DATABASE_EXCEPTIONS:
        app.add_exception_handler(exc_type, _database_error_handler)


__all__ = [
    "ErrorCode",
    "error_body",
    "error_bytes",
    "error_response",
    "register_exception_handlers",
]
