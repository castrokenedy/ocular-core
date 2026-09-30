"""OpenTelemetry hook — opt-in, off by default.

With OTEL_ENABLED=true and the `otel` extra installed, FastAPI and SQLAlchemy
are auto-instrumented and spans are exported via OTLP (standard OTEL_* env vars,
e.g. OTEL_EXPORTER_OTLP_ENDPOINT pointing to an ADOT/CloudWatch collector).
No collector is configured in v0.1.
"""

from __future__ import annotations

from fastapi import FastAPI

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def setup_telemetry(app: FastAPI, settings: Settings) -> bool:
    if not settings.otel_enabled:
        return False
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
            OTLPSpanExporter,
        )
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError:
        logger.warning(
            "telemetry.unavailable",
            extra={"event": "telemetry.unavailable", "reason": "otel extra not installed"},
        )
        return False

    provider = TracerProvider(
        resource=Resource.create(
            {
                "service.name": settings.service_name,
                "deployment.environment": settings.environment.value,
            }
        )
    )
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app, excluded_urls="/health/live,/health/ready")
    logger.info("telemetry.enabled", extra={"event": "telemetry.enabled"})
    return True
