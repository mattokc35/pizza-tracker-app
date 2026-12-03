import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_or_create_current_user
from app.crud import compute_slice_average_rating
from app.database import get_db
from app.models import Pizzeria, Slice, User
from app.schemas import SliceCreate, SliceOut

router = APIRouter(prefix="/pizzerias/{pizzeria_id}/slices", tags=["slices"])


@router.post("", response_model=SliceOut, status_code=201)
def create_slice(
    pizzeria_id: uuid.UUID,
    payload: SliceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_or_create_current_user),
):
    pizzeria = db.get(Pizzeria, pizzeria_id)
    if pizzeria is None:
        raise HTTPException(status_code=404, detail="Pizzeria not found")

    slice_ = Slice(
        **payload.model_dump(), pizzeria_id=pizzeria_id, created_by=current_user.id
    )
    db.add(slice_)
    db.commit()
    db.refresh(slice_)
    out = SliceOut.model_validate(slice_)
    out.average_rating = None
    return out


@router.get("", response_model=list[SliceOut])
def list_slices(pizzeria_id: uuid.UUID, db: Session = Depends(get_db)):
    pizzeria = db.get(Pizzeria, pizzeria_id)
    if pizzeria is None:
        raise HTTPException(status_code=404, detail="Pizzeria not found")

    slices = (
        db.query(Slice)
        .filter(Slice.pizzeria_id == pizzeria_id)
        .order_by(Slice.created_at.desc())
        .all()
    )
    outs = []
    for s in slices:
        out = SliceOut.model_validate(s)
        out.average_rating = compute_slice_average_rating(db, s.id)
        outs.append(out)
    return outs
