import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_or_create_current_user
from app.crud import compute_slice_average_rating
from app.database import get_db
from app.models import Rating, Slice, User
from app.schemas import RatingCreate, RatingListOut, RatingOut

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
