"""Photo upload + flagging endpoints (Phase 4 — Media).

Upload flow: the client never sends raw photo bytes through this API.
1. POST /ratings/{rating_id}/photos/presign — validates limits, creates a
   ``Photo`` row (``awaiting_upload``), returns a presigned PUT URL.
2. The client PUTs the raw file bytes directly to that URL (real S3 in
   production; a local dev-only route in stub mode — see
   ``put_stub_storage_object`` below).
3. POST .../photos/{photo_id}/complete — flips the row to ``processing``
   and enqueues the ``process_photo`` Celery task (EXIF stripping + AI
   tagging; see app/tasks.py), which flips it to ``ready``/``rejected``.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_effective_role, get_or_create_current_user, require_moderator
from app.config import settings
from app.crud import list_pending_photo_flags
from app.database import get_db
from app.image_processing import extension_for_content_type
from app.models import (
    FlagStatus,
    ModerationAction,
    ModerationActionType,
    Photo,
    PhotoFlag,
    PhotoModerationStatus,
    PhotoStatus,
    Rating,
    User,
    UserRole,
)
from app.schemas import (
    ModerationActionOut,
    PhotoFlagCreate,
    PhotoFlagOut,
    PhotoFlagQueueListOut,
    PhotoOut,
    PhotoPresignOut,
    PhotoPresignRequest,
    ResolvePhotoFlagRequest,
)
from app.storage import get_storage_client

router = APIRouter(prefix="/ratings/{rating_id}/photos", tags=["photos"])
photo_router = APIRouter(prefix="/photos/{photo_id}", tags=["photos"])
dev_storage_router = APIRouter(tags=["photos"])


def _require_rating(db: Session, rating_id: uuid.UUID) -> Rating:
    rating = db.get(Rating, rating_id)
    if rating is None:
        raise HTTPException(status_code=404, detail="Rating not found")
    return rating


@router.post("/presign", response_model=PhotoPresignOut, status_code=201)
def presign_photo_upload(
    rating_id: uuid.UUID,
    payload: PhotoPresignRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_or_create_current_user),
):
    _require_rating(db, rating_id)  # 404s if the rating doesn't exist

    if payload.content_type not in settings.allowed_photo_content_types:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported content type: {payload.content_type}",
        )
    if payload.size_bytes > settings.max_photo_size_bytes:
        raise HTTPException(
            status_code=422,
            detail=f"File exceeds the {settings.max_photo_size_bytes} byte limit",
        )

    existing_count = (
        db.query(Photo)
        .filter(
            Photo.rating_id == rating_id,
            Photo.status != PhotoStatus.rejected,
        )
        .count()
    )
    if existing_count >= settings.max_photos_per_rating:
        raise HTTPException(
            status_code=422,
            detail=f"A rating may have at most {settings.max_photos_per_rating} photos",
        )

    storage = get_storage_client()
    extension = extension_for_content_type(payload.content_type)
    presigned = storage.create_presigned_upload(
        content_type=payload.content_type, extension=extension
    )

    photo = Photo(
        rating_id=rating_id,
        uploaded_by=current_user.id,
        storage_key=presigned.key,
        content_type=payload.content_type,
        size_bytes=payload.size_bytes,
        status=PhotoStatus.awaiting_upload,
    )
    db.add(photo)
    db.commit()
    db.refresh(photo)

    return PhotoPresignOut(
        photo_id=photo.id,
        upload_url=presigned.upload_url,
        required_headers=presigned.required_headers,
    )


@router.post(
    "/{photo_id}/complete", response_model=PhotoOut, status_code=202
)
def complete_photo_upload(
    rating_id: uuid.UUID,
    photo_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_or_create_current_user),
):
    photo = db.get(Photo, photo_id)
    if photo is None or photo.rating_id != rating_id:
        raise HTTPException(status_code=404, detail="Photo not found")
    if photo.uploaded_by != current_user.id:
        raise HTTPException(
            status_code=403, detail="Only the uploader can complete this upload"
        )
    if photo.status != PhotoStatus.awaiting_upload:
        raise HTTPException(status_code=409, detail="Photo already completed")

    photo.status = PhotoStatus.processing
    db.add(photo)
    db.commit()
    db.refresh(photo)

    # Imported lazily so routers never need a Celery broker connection
    # unless/until a photo is actually completed.
    from app.tasks import process_photo

    process_photo.delay(str(photo.id))
    # In real (non-eager) deployments the task runs on a separate worker,
    # so this refresh is a no-op (the row is still "processing"). In
    # eager/test mode, `.delay()` above already ran the task synchronously
    # to completion against its own DB session/commit, so this refresh
    # picks up the final ready/rejected state rather than returning the
    # now-stale in-memory "processing" snapshot.
    db.refresh(photo)
    return photo


@router.delete("/{photo_id}", status_code=204)
def delete_photo(
    rating_id: uuid.UUID,
    photo_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_or_create_current_user),
    effective_role: UserRole = Depends(get_effective_role),
):
    photo = db.get(Photo, photo_id)
    if photo is None or photo.rating_id != rating_id:
        raise HTTPException(status_code=404, detail="Photo not found")
    if photo.uploaded_by != current_user.id and effective_role not in (
        UserRole.moderator,
        UserRole.admin,
    ):
        raise HTTPException(status_code=403, detail="Not authorized to delete this photo")

    db.delete(photo)
    db.commit()


@photo_router.post("/flags", response_model=PhotoFlagOut, status_code=201)
def flag_photo(
    photo_id: uuid.UUID,
    payload: PhotoFlagCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_or_create_current_user),
):
    """Any authenticated user can flag a photo for moderator review. A
    given user may only flag a given photo once (409 on repeat)."""
    photo = db.get(Photo, photo_id)
    if photo is None:
        raise HTTPException(status_code=404, detail="Photo not found")

    flag = PhotoFlag(
        photo_id=photo_id,
        flagged_by=current_user.id,
        reason=payload.reason,
        notes=payload.notes,
    )
    db.add(flag)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="You have already flagged this photo"
        ) from exc
    db.refresh(flag)
    return flag


# ---------------------------------------------------------------------------
# Moderation: photo flag queue (mirrors app/routers/moderation.py)
# ---------------------------------------------------------------------------
moderation_router = APIRouter(prefix="/moderation", tags=["moderation"])


@moderation_router.get("/photo-flags", response_model=PhotoFlagQueueListOut)
def list_photo_flags(
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_moderator),
):
    items, total = list_pending_photo_flags(db, status, page, page_size)
    return PhotoFlagQueueListOut(items=items, total=total)


@moderation_router.post(
    "/photo-flags/{flag_id}/resolve", response_model=ModerationActionOut
)
def resolve_photo_flag(
    flag_id: uuid.UUID,
    payload: ResolvePhotoFlagRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_moderator),
):
    """Admin/moderator-only: dismiss a flag, or remove the flagged photo
    (soft-delete via moderation_status, keeping the row + audit trail)."""
    flag = db.get(PhotoFlag, flag_id)
    if flag is None:
        raise HTTPException(status_code=404, detail="Flag not found")
    if flag.status != FlagStatus.pending:
        raise HTTPException(status_code=409, detail="Flag already resolved")

    if payload.action == "dismiss":
        flag.status = FlagStatus.dismissed
        action_type = ModerationActionType.dismiss_photo_flag
        target_type, target_id = "photo_flag", flag.id
    elif payload.action == "remove_photo":
        flag.status = FlagStatus.actioned
        photo = db.get(Photo, flag.photo_id)
        if photo is not None:
            photo.moderation_status = PhotoModerationStatus.removed
            db.add(photo)
        action_type = ModerationActionType.remove_photo
        target_type, target_id = "photo", flag.photo_id
    else:
        raise HTTPException(
            status_code=422, detail="action must be 'dismiss' or 'remove_photo'"
        )

    flag.resolved_by = current_user.id
    flag.resolved_at = datetime.now(timezone.utc)
    db.add(flag)
    action = ModerationAction(
        actor_id=current_user.id,
        action=action_type,
        target_type=target_type,
        target_id=target_id,
    )
    db.add(action)
    db.commit()
    db.refresh(action)
    return action


# ---------------------------------------------------------------------------
# Dev-only stub storage route: accepts the raw PUT a real S3 presigned URL
# would, when STORAGE_PROVIDER=stub. Never used/mounted meaningfully once
# real S3 is configured (clients PUT straight to AWS instead).
# ---------------------------------------------------------------------------
@dev_storage_router.put("/dev/stub-storage/{key:path}", status_code=204)
async def put_stub_storage_object(key: str, request: Request):
    if settings.storage_provider != "stub":
        raise HTTPException(status_code=404, detail="Not found")
    body = await request.body()
    storage = get_storage_client()
    content_type = request.headers.get("content-type", "application/octet-stream")
    storage.write_bytes(key, body, content_type=content_type)


@dev_storage_router.get("/dev/stub-storage/{key:path}")
def get_stub_storage_object(key: str):
    if settings.storage_provider != "stub":
        raise HTTPException(status_code=404, detail="Not found")
    from fastapi.responses import Response

    storage = get_storage_client()
    try:
        data = storage.read_bytes(key)
    except OSError:
        raise HTTPException(status_code=404, detail="Not found")
    return Response(content=data)
