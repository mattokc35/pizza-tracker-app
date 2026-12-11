"""Observability: error tracking (Sentry) + structured logging (Phase 7 —
Privacy & Hardening).

Follows the same stub/no-op pattern as Auth0/geocoding/storage/AI
tagging/concierge LLM elsewhere in this codebase: until a real Sentry DSN
is configured (``settings.sentry_dsn`` is blank, the default),
``init_observability()`` is a no-op, so local dev/CI never need a real
Sentry account. Set ``SENTRY_DSN`` (and optionally ``SENTRY_ENVIRONMENT``,
``SENTRY_TRACES_SAMPLE_RATE``) in the environment to start reporting errors
for both the FastAPI process and Celery workers/beat.

Structured logging has no external dependency to stub out — it's always
enabled, defaulting to plain text (readable in local dev) and switchable to
single-line JSON (``LOG_FORMAT=json``) for CloudWatch Logs Insights-style
querying in deployed environments.
"""
from __future__ import annotations

import json
import logging
import sys
import uuid
from contextvars import ContextVar

from app.config import settings

# Holds the current request's id so log records emitted anywhere during
# that request (including from deep in crud.py/service code, not just
# middleware) can be tagged with it — see _JsonLogFormatter.format() and
# RequestIdMiddleware below.
_request_id_ctx: ContextVar[str | None] = ContextVar("request_id", default=None)


class _JsonLogFormatter(logging.Formatter):
    """Renders each log record as a single-line JSON object.

    CloudWatch Logs Insights (and most other structured-log viewers) can
    filter/query individual fields when logs are shipped as one JSON object
    per line, rather than freeform text.
    """

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        request_id = _request_id_ctx.get()
        if request_id is not None:
            payload["request_id"] = request_id
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def configure_logging() -> None:
    """Configure the root logger's level/format.

    Safe to call multiple times (e.g. once from the FastAPI app and once
    from the Celery app in the same process during tests) — it always
    resets the root logger's handlers rather than stacking duplicates.
    """
    root = logging.getLogger()
    root.setLevel(settings.log_level)
    for handler in list(root.handlers):
        root.removeHandler(handler)

    handler = logging.StreamHandler(sys.stdout)
    if settings.log_format == "json":
        handler.setFormatter(_JsonLogFormatter())
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
    root.addHandler(handler)


def init_observability(*, with_celery: bool = False) -> None:
    """Initialize Sentry (if configured) and structured logging.

    No-op for Sentry when ``settings.sentry_dsn`` is blank — the default,
    so running the API or a Celery worker/beat process locally or in CI
    never requires a real Sentry account. Pass ``with_celery=True`` from
    the Celery app module to also enable Sentry's Celery integration
    (reports task failures, not just HTTP request errors).
    """
    configure_logging()

    if not settings.sentry_dsn:
        return

    import sentry_sdk
    from sentry_sdk.integrations.logging import LoggingIntegration

    integrations = [
        LoggingIntegration(level=logging.INFO, event_level=logging.ERROR),
    ]
    if with_celery:
        from sentry_sdk.integrations.celery import CeleryIntegration

        integrations.append(CeleryIntegration())
    else:
        from sentry_sdk.integrations.fastapi import FastApiIntegration
        from sentry_sdk.integrations.starlette import StarletteIntegration

        integrations.extend([StarletteIntegration(), FastApiIntegration()])

    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.sentry_environment,
        traces_sample_rate=settings.sentry_traces_sample_rate,
        integrations=integrations,
    )


async def _request_id_middleware(request, call_next):
    """Tag every request/response with an `X-Request-Id`.

    The id is also stashed in a contextvar so structured JSON log lines
    emitted anywhere while handling this request include it (see
    `_JsonLogFormatter`), making it possible to correlate a single
    request's log lines and its Sentry event (if any) in CloudWatch.
    """
    request_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
    token = _request_id_ctx.set(request_id)
    try:
        response = await call_next(request)
    finally:
        _request_id_ctx.reset(token)
    response.headers["X-Request-Id"] = request_id
    return response


def add_request_id_middleware(app) -> None:
    """Register the request-id middleware on a FastAPI app."""
    app.middleware("http")(_request_id_middleware)

