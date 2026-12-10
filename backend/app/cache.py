"""Pluggable cache client (Phase 5 — Intelligence).

Structured the same way geocoding/storage/AI-tagging were stubbed in
earlier phases (see app/geocoding.py, app/storage.py, app/ai_tagging.py):
a real Redis-backed client is used when configured, with an in-process
stub as the default so local dev/CI (and pytest, which already forces
Celery into eager mode) never require a running Redis instance.

Used by app/recommendations.py to cache each user's precomputed
collaborative-filtering neighbor list (see
app.tasks.recompute_similarity_cache). This cache is *not* an aggregate
rating: it's a derived, safely-recomputable similarity graph, cheap to
lose (falls back to a live computation or cold-start), so it's kept out of
Postgres entirely rather than becoming a new stored column/table of
"truth" alongside the always-computed-live rating aggregates.
"""
from __future__ import annotations

import json
import time
from typing import Any, Optional, Protocol

from app.config import settings


class CacheClient(Protocol):
    def get_json(self, key: str) -> Optional[Any]:
        ...

    def set_json(self, key: str, value: Any, ttl_seconds: int) -> None:
        ...


class StubCacheClient:
    """In-process dict-backed cache with TTL support. Per-process only (not
    shared across workers/requests in a real multi-process deployment) —
    fine for local dev/CI/tests, where it mainly exists so
    get_cache_client() always returns something usable without a real
    Redis instance."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[float, str]] = {}

    def get_json(self, key: str) -> Optional[Any]:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, raw = entry
        if time.monotonic() >= expires_at:
            self._store.pop(key, None)
            return None
        return json.loads(raw)

    def set_json(self, key: str, value: Any, ttl_seconds: int) -> None:
        self._store[key] = (time.monotonic() + ttl_seconds, json.dumps(value))


class RedisCacheClient:
    """Real Redis-backed cache, used once CACHE_PROVIDER=redis is set
    (shares the same Redis instance/URL as Celery's broker by default)."""

    def __init__(self, url: str):
        import redis

        self._client = redis.Redis.from_url(url)

    def get_json(self, key: str) -> Optional[Any]:
        raw = self._client.get(key)
        if raw is None:
            return None
        return json.loads(raw)

    def set_json(self, key: str, value: Any, ttl_seconds: int) -> None:
        self._client.set(key, json.dumps(value), ex=ttl_seconds)


_stub_singleton = StubCacheClient()


def get_cache_client() -> CacheClient:
    """Factory: returns the configured cache client. Defaults to the
    process-local stub; set CACHE_PROVIDER=redis (plus CACHE_REDIS_URL, or
    it reuses CELERY_BROKER_URL) for a real shared cache."""
    if settings.cache_provider == "redis":
        return RedisCacheClient(settings.cache_redis_url or settings.celery_broker_url)
    # A single shared stub instance (not a fresh one per call) so values
    # written by one request are visible to a later one within the same
    # process — matters for tests exercising write-then-read.
    return _stub_singleton
