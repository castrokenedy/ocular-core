"""Pure-ASGI middleware (no BaseHTTPMiddleware: keeps contextvars and streaming intact).

RequestContextMiddleware — outermost application middleware:
  * resolves request_id / correlation_id (X-Request-ID / X-Correlation-ID)
  * binds them to contextvars for logs, events and jobs
  * echoes both headers on every response (errors included)
  * enforces the body size limit (Content-Length and streamed bytes); JSON routes use
    MAX_JSON_BODY_BYTES, routes listed in `body_limits` (DICOM upload) their own limit
  * emits one structured access log line per request
  * last-resort error boundary: unexpected exceptions become INTERNAL_ERROR (500)
    with no stack trace in the response.
"""

from __future__ import annotations

import time
from typing import Any

from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.errors import error_bytes
from app.core.context import (
    connector_id_var,
    correlation_id_var,
    organization_id_var,
    request_id_var,
    resolve_request_ids,
)
from app.core.logging import get_logger
from app.domain.errors import InternalError, PayloadTooLarge

logger = get_logger("app.access")


class _BodyTooLarge(StarletteHTTPException):
    """Raised from `receive`. Being an HTTPException, FastAPI's body parser re-raises
    it untouched, so it is rendered as INVALID_REQUEST/413 by the handlers."""

    def __init__(self) -> None:
        super().__init__(status_code=413)


class RequestContextMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        *,
        max_body_bytes: int,
        body_limits: tuple[tuple[str, int], ...] = (),
    ) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes
        self.body_limits = body_limits  # (exact path, limit)

    def _limit_for(self, path: str) -> int:
        for route, limit in self.body_limits:
            if path == route:
                return limit
        return self.max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        ids = resolve_request_ids(headers.get("x-request-id"), headers.get("x-correlation-id"))
        tokens = [
            request_id_var.set(ids.request_id),
            correlation_id_var.set(ids.correlation_id),
            connector_id_var.set(None),
            organization_id_var.set(None),
        ]
        started = time.perf_counter()
        status_code = 500
        response_started = False

        async def send_with_ids(message: Message) -> None:
            nonlocal status_code, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status_code = message["status"]
                mutable = MutableHeaders(scope=message)
                mutable["X-Request-ID"] = ids.request_id
                mutable["X-Correlation-ID"] = ids.correlation_id
                mutable["Cache-Control"] = "no-store"
                mutable["X-Content-Type-Options"] = "nosniff"
            await send(message)

        received = 0
        max_body_bytes = self._limit_for(str(scope.get("path", "")))

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > max_body_bytes:
                    raise _BodyTooLarge()
            return message

        try:
            declared = headers.get("content-length")
            if declared is not None and declared.isdigit() and int(declared) > max_body_bytes:
                await self._send_error(send_with_ids, PayloadTooLarge())
            else:
                await self.app(scope, limited_receive, send_with_ids)
        except _BodyTooLarge:
            if not response_started:
                await self._send_error(send_with_ids, PayloadTooLarge())
        except Exception:
            logger.exception("gateway.unhandled_error", extra={"event": "gateway.unhandled_error"})
            if not response_started:
                await self._send_error(send_with_ids, InternalError())
            else:
                raise
        finally:
            logger.info(
                "http.request",
                extra={
                    "event": "http.request",
                    "method": scope.get("method"),
                    "path": scope.get("path"),
                    "status_code": status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                },
            )
            for var, token in zip(
                (request_id_var, correlation_id_var, connector_id_var, organization_id_var),
                tokens,
                strict=True,
            ):
                var.reset(token)

    @staticmethod
    async def _send_error(send: Any, exc: InternalError | PayloadTooLarge) -> None:
        body = error_bytes(exc)
        await send(
            {
                "type": "http.response.start",
                "status": exc.http_status,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
