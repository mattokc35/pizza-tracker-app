"""Celery tasks (Phase 4 — Media): async photo processing.

``process_photo`` is enqueued right after a client confirms its raw upload
succeeded (see POST /ratings/{rating_id}/photos/{photo_id}/complete). It
never runs as part of the request/response cycle — by the time a photo is
visible to other users, it has already been EXIF-stripped and tagged.
"""
from __future__ import annotations

import uuid

from app import database
from app.ai_tagging import get_ai_tagging_client
from app.celery_app import celery_app
from app.image_processing import InvalidImageError, strip_exif_and_validate
from app.models import Photo, PhotoStatus, PhotoTag
from app.recommendations import (
    build_user_slice_vectors,
    cache_neighbors_for_user,
    compute_neighbors_for_user,
)
from app.storage import get_storage_client


@celery_app.task(name="app.tasks.process_photo")
def process_photo(photo_id: str) -> None:
    # Imported via the module (not `from app.database import SessionLocal`)
    # so tests can monkeypatch `app.database.SessionLocal` to the same
    # in-memory test engine the request-handling session uses, and the
    # eager-mode task (see settings.celery_task_always_eager) sees it.
    db = database.SessionLocal()
    try:
        photo = db.get(Photo, uuid.UUID(photo_id))
        if photo is None:
            return

        storage = get_storage_client()
        try:
            raw_bytes = storage.read_bytes(photo.storage_key)
            processed = strip_exif_and_validate(raw_bytes, photo.content_type)
        except (InvalidImageError, OSError):
            photo.status = PhotoStatus.rejected
            db.add(photo)
            db.commit()
            return

        # Overwrite the same key with the EXIF-stripped bytes — the raw
        # upload with metadata is never retained once processing succeeds.
        storage.write_bytes(
            photo.storage_key, processed.data, content_type=photo.content_type
        )
        photo.width = processed.width
        photo.height = processed.height
        photo.size_bytes = len(processed.data)

        tagger = get_ai_tagging_client()
        for result in tagger.tag_image(processed.data):
            db.add(
                PhotoTag(
                    photo_id=photo.id,
                    label=result.label,
                    confidence=result.confidence,
                )
            )

        photo.status = PhotoStatus.ready
        db.add(photo)
        db.commit()
    finally:
        db.close()


@celery_app.task(name="app.tasks.recompute_similarity_cache")
def recompute_similarity_cache() -> None:
    """Periodic job (see app.celery_app's beat schedule) that refreshes the
    collaborative-filtering similarity cache (see app/cache.py,
    app/recommendations.py) for every user who has rated at least one
    slice. Building all users' rating vectors once up front, instead of
    inside compute_neighbors_for_user per user, avoids an O(users^2) query
    cost from re-fetching the same data for every user.

    Request-time code (app.recommendations.get_similar_users) never calls
    this directly — it reads whatever this job last cached, falling back
    to a live (single-user) computation on a cache miss.
    """
    db = database.SessionLocal()
    try:
        vectors = build_user_slice_vectors(db)
        for user_id in vectors:
            neighbors = compute_neighbors_for_user(db, user_id, vectors=vectors)
            cache_neighbors_for_user(user_id, neighbors)
    finally:
        db.close()
