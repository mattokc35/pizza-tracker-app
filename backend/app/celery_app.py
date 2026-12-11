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
from app.observability import init_observability

init_observability(with_celery=True)

celery_app = Celery(
    "pizza_tracker",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)
celery_app.conf.task_always_eager = settings.celery_task_always_eager
celery_app.conf.task_eager_propagates = settings.celery_task_always_eager

# Periodic job (Phase 5 — Intelligence): refreshes the collaborative-
# filtering similarity cache (see app/recommendations.py, app/cache.py) so
# request-time recommendation lookups read a precomputed neighbor list
# instead of recomputing it from scratch on every request. Requires a
# separate `celery -A app.celery_app beat` process (see docker-compose.yml's
# `beat` service) in addition to the existing worker.
celery_app.conf.beat_schedule = {
    "recompute-similarity-cache": {
        "task": "app.tasks.recompute_similarity_cache",
        "schedule": settings.cf_similarity_recompute_interval_seconds,
    },
    # Enforces the account-deletion retention policy (Phase 7 — Privacy &
    # Hardening): purges any user row past its soft-delete TTL. See
    # app/tasks.py, docs/DATA_RETENTION.md.
    "purge-expired-deleted-users": {
        "task": "app.tasks.purge_expired_deleted_users",
        "schedule": settings.account_deletion_purge_interval_seconds,
    },
}

# Import task modules so they're registered with this Celery app, both for
# the worker process and for eager/in-process execution in tests.
from app import tasks  # noqa: E402,F401
