import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_or_create_current_user, require_moderator
from app.crud import compute_slice_average_rating
from app.database import get_db
from app.models import (
    ModerationAction,
    ModerationActionType,
    Rating,
    RatingFlag,
    Slice,
    User,
)
from app.schemas import (
    RatingCreate,
    RatingFlagCreate,
    RatingFlagOut,
    RatingListOut,
    RatingOut,
)

router = APIRouter(prefix="/slices/{slice_id}/ratings", tags=["ratings"])


@router.post("", response_model=RatingOut, status_code=201)
def create_rating(
    slice_id: uuid.UUID,
    payload: RatingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_or_create_current_user),
):
    slice_ = db.get(Slice, slice_id)
    if slice_ is None:
        raise HTTPException(status_code=404, detail="Slice not found")

    rating = Rating(**payload.model_dump(), slice_id=slice_id, user_id=current_user.id)
    db.add(rating)
    db.commit()
    db.refresh(rating)
    return rating


@router.get("", response_model=RatingListOut)
def list_ratings(slice_id: uuid.UUID, db: Session = Depends(get_db)):
    slice_ = db.get(Slice, slice_id)
    if slice_ is None:
        raise HTTPException(status_code=404, detail="Slice not found")

    ratings = (
        db.query(Rating)
        .filter(Rating.slice_id == slice_id)
        .order_by(Rating.created_at.desc())
        .all()
    )
    average = compute_slice_average_rating(db, slice_id)
    return RatingListOut(items=ratings, average_rating=average)


# A direct-delete + flagging API for a single rating, addressed without the
# slice_id (ratings have globally unique ids), so this uses its own router
# prefix rather than nesting under /slices/{slice_id}/ratings.
rating_router = APIRouter(prefix="/ratings/{rating_id}", tags=["ratings"])


@rating_router.post("/flags", response_model=RatingFlagOut, status_code=201)
def flag_rating(
    rating_id: uuid.UUID,
    payload: RatingFlagCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_or_create_current_user),
):
    """Any authenticated user can flag a rating for moderator review. A
    given user may only flag a given rating once (409 on repeat)."""
    rating = db.get(Rating, rating_id)
    if rating is None:
        raise HTTPException(status_code=404, detail="Rating not found")

    flag = RatingFlag(
        rating_id=rating_id,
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
            status_code=409, detail="You have already flagged this rating"
        ) from exc
    db.refresh(flag)
    return flag


@rating_router.delete("", status_code=204)
def delete_rating(
    rating_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_moderator),
):
    """Admin/moderator only direct delete (outside the flag-resolution
    flow), audit logged."""
    rating = db.get(Rating, rating_id)
    if rating is None:
        raise HTTPException(status_code=404, detail="Rating not found")

    db.delete(rating)
    db.add(
        ModerationAction(
            actor_id=current_user.id,
            action=ModerationActionType.delete_rating,
            target_type="rating",
            target_id=rating_id,
        )
    )
    db.commit()
