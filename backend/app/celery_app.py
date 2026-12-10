"""Celery application (Phase 4 — Media): async photo processing queue.

The worker process is started separately (see docker-compose.yml's
``worker`` service: ``celery -A app.celery_app worker``). The FastAPI
process only ever *enqueues* tasks (see app/routers/photos.py); it never
runs them in-process except when ``settings.celery_task_always_eager`` is
set (used by the test suite, so pytest doesn't require a running
Redis/worker).
"""
from celery import Celery

from app.config import settings

celery_app = Celery(
    "pizza_tracker",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)
celery_app.conf.task_always_eager = settings.celery_task_always_eager
celery_app.conf.task_eager_propagates = settings.celery_task_always_eager

# Import task modules so they're registered with this Celery app, both for
# the worker process and for eager/in-process execution in tests.
from app import tasks  # noqa: E402,F401
