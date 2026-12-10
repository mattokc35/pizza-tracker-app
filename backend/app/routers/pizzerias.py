import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import get_or_create_current_user, require_moderator
from app.crud import (
    compute_average_ratings_for_pizzerias,
    compute_pizzeria_average_rating,
    compute_slice_average_rating,
    list_pizzerias_near,
)
from app.database import get_db
from app.geocoding import get_geocoding_client
from app.models import ModerationAction, ModerationActionType, Pizzeria, Slice, User
from app.schemas import (
    PizzeriaCreate,
    PizzeriaDetailOut,
    PizzeriaListOut,
    PizzeriaOut,
    PizzeriaUpdate,
    SliceOut,
)

router = APIRouter(prefix="/pizzerias", tags=["pizzerias"])


@router.post("", response_model=PizzeriaOut, status_code=201)
def create_pizzeria(
    payload: PizzeriaCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_or_create_current_user),
):
    data = payload.model_dump()
    # Geocode the address into lat/lng unless the caller already supplied
    # explicit coordinates. See app/geocoding.py for the pluggable
    # real-provider/stub-fallback client.
    if data.get("lat") is None and data.get("lng") is None and data.get("address"):
        result = get_geocoding_client().geocode(data["address"])
        if result is not None:
            data["lat"] = result.lat
            data["lng"] = result.lng

    pizzeria = Pizzeria(**data, created_by=current_user.id)
    db.add(pizzeria)
    db.commit()
    db.refresh(pizzeria)
    return pizzeria


@router.get("", response_model=PizzeriaListOut)
def list_pizzerias(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    lat: float | None = Query(
        default=None, description="Latitude for 'near me' search"
    ),
    lng: float | None = Query(
        default=None, description="Longitude for 'near me' search"
    ),
    radius_miles: float = Query(
        default=3.0, gt=0, description="Search radius in miles (used with lat/lng)"
    ),
    db: Session = Depends(get_db),
):
    # Privacy note (Phase 7 audit): lat/lng here are transient request
    # params used only to build a PostGIS proximity filter for this single
    # response. They are never written to the database, a session, or a
    # log line — no geolocation history is persisted anywhere in this flow.
    if lat is not None and lng is not None:
        items, total = list_pizzerias_near(
            db,
            lat=lat,
            lng=lng,
            radius_miles=radius_miles,
            page=page,
            page_size=page_size,
        )
        return PizzeriaListOut(items=items, total=total, page=page, page_size=page_size)

    total = db.query(Pizzeria).count()
    pizzerias = (
        db.query(Pizzeria)
        .order_by(Pizzeria.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    ratings = compute_average_ratings_for_pizzerias(db, [p.id for p in pizzerias])
    items = [
        PizzeriaOut.model_validate(p).model_copy(
            update={"average_rating": ratings.get(p.id)}
        )
        for p in pizzerias
    ]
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


@router.patch("/{pizzeria_id}", response_model=PizzeriaOut)
def update_pizzeria(
    pizzeria_id: uuid.UUID,
    payload: PizzeriaUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_moderator),
):
    """Admin/moderator only."""
    pizzeria = db.get(Pizzeria, pizzeria_id)
    if pizzeria is None:
        raise HTTPException(status_code=404, detail="Pizzeria not found")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(pizzeria, field, value)
    db.add(pizzeria)
    db.commit()
    db.refresh(pizzeria)
    out = PizzeriaOut.model_validate(pizzeria)
    out.average_rating = compute_pizzeria_average_rating(db, pizzeria_id)
    return out


@router.delete("/{pizzeria_id}", status_code=204)
def delete_pizzeria(
    pizzeria_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_moderator),
):
    """Admin/moderator only. Cascades to slices/ratings via existing FK
    cascade rules."""
    pizzeria = db.get(Pizzeria, pizzeria_id)
    if pizzeria is None:
        raise HTTPException(status_code=404, detail="Pizzeria not found")

    db.delete(pizzeria)
    db.add(
        ModerationAction(
            actor_id=current_user.id,
            action=ModerationActionType.delete_pizzeria,
            target_type="pizzeria",
            target_id=pizzeria_id,
            notes=f"name: {pizzeria.name}",
        )
    )
    db.commit()
