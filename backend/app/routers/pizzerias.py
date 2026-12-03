import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import get_or_create_current_user
from app.crud import compute_pizzeria_average_rating, compute_slice_average_rating
from app.database import get_db
from app.models import Pizzeria, Slice, User
from app.schemas import (
    PizzeriaCreate,
    PizzeriaDetailOut,
    PizzeriaListOut,
    PizzeriaOut,
    SliceOut,
)

router = APIRouter(prefix="/pizzerias", tags=["pizzerias"])


@router.post("", response_model=PizzeriaOut, status_code=201)
def create_pizzeria(
    payload: PizzeriaCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_or_create_current_user),
):
    pizzeria = Pizzeria(**payload.model_dump(), created_by=current_user.id)
    db.add(pizzeria)
    db.commit()
    db.refresh(pizzeria)
    return pizzeria


@router.get("", response_model=PizzeriaListOut)
def list_pizzerias(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    total = db.query(Pizzeria).count()
    items = (
        db.query(Pizzeria)
        .order_by(Pizzeria.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PizzeriaListOut(items=items, total=total, page=page, page_size=page_size)


@router.get("/{pizzeria_id}", response_model=PizzeriaDetailOut)
def get_pizzeria(pizzeria_id: uuid.UUID, db: Session = Depends(get_db)):
    pizzeria = db.get(Pizzeria, pizzeria_id)
    if pizzeria is None:
        raise HTTPException(status_code=404, detail="Pizzeria not found")

    slices = (
        db.query(Slice)
        .filter(Slice.pizzeria_id == pizzeria_id)
        .order_by(Slice.created_at.desc())
        .all()
    )
    slice_outs = []
    for s in slices:
        slice_out = SliceOut.model_validate(s)
        slice_out.average_rating = compute_slice_average_rating(db, s.id)
        slice_outs.append(slice_out)

    detail = PizzeriaDetailOut.model_validate(pizzeria)
    detail.average_rating = compute_pizzeria_average_rating(db, pizzeria_id)
    detail.slices = slice_outs
    return detail
