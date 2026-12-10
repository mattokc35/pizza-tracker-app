from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_or_create_current_user
from app.crud import normalize_username_candidate, unique_username
from app.database import get_db
from app.models import ALL_RATING_FIELDS, User
from app.recommendations import get_user_weights, upsert_user_weights
from app.schemas import (
    AttributeWeightsIn,
    AttributeWeightsOut,
    MyProfileUpdate,
    ProfileSyncIn,
    UserOut,
)

router = APIRouter(tags=["me"])


@router.get("/me", response_model=UserOut)
def read_current_user(current_user: User = Depends(get_or_create_current_user)):
    """Return (and lazily create) the DB user matching the caller's JWT."""
    return current_user


@router.post("/me/sync-profile", response_model=UserOut)
def sync_profile(
    payload: ProfileSyncIn,
    current_user: User = Depends(get_or_create_current_user),
    db: Session = Depends(get_db),
):
    """Fill in `name`/`username` from the Auth0 ID-token-derived profile the
    frontend has (and the backend can't see from the access token alone).
    Called automatically right after login; a no-op once the user has
    manually edited a field (see update_my_profile) or nothing changed."""
    changed = False

    if (
        payload.name
        and not current_user.name_edited
        and current_user.name != payload.name
    ):
        current_user.name = payload.name
        changed = True

    if not current_user.username_edited:
        raw_candidate = payload.nickname or (
            payload.email.split("@")[0] if payload.email else None
        )
        if raw_candidate:
            candidate = normalize_username_candidate(raw_candidate)
            if candidate != current_user.username:
                current_user.username = unique_username(
                    db, candidate, exclude_user_id=current_user.id
                )
                changed = True

    if changed:
        db.add(current_user)
        db.commit()
        db.refresh(current_user)
    return current_user


@router.patch("/me", response_model=UserOut)
def update_my_profile(
    payload: MyProfileUpdate,
    current_user: User = Depends(get_or_create_current_user),
    db: Session = Depends(get_db),
):
    """Self-service edit. Marks whichever field(s) are set as manually
    edited, so future sync_profile calls stop overwriting them."""
    if payload.name is not None:
        current_user.name = payload.name
        current_user.name_edited = True

    if payload.username is not None:
        existing = (
            db.query(User)
            .filter(User.username == payload.username, User.id != current_user.id)
            .one_or_none()
        )
        if existing is not None:
            raise HTTPException(status_code=409, detail="Username already taken")
        current_user.username = payload.username
        current_user.username_edited = True

    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return current_user


@router.get("/me/weights", response_model=AttributeWeightsOut)
def read_my_weights(
    current_user: User = Depends(get_or_create_current_user),
    db: Session = Depends(get_db),
):
    """Current user's per-attribute recommendation weights (see
    app.recommendations), defaulted to 5 (neutral) for every attribute if
    they haven't customized any yet."""
    return get_user_weights(db, current_user.id)


@router.put("/me/weights", response_model=AttributeWeightsOut)
def update_my_weights(
    payload: AttributeWeightsIn,
    current_user: User = Depends(get_or_create_current_user),
    db: Session = Depends(get_db),
):
    """Full replace of the current user's attribute weights — all 20
    fields are required on every PUT."""
    weights = {
        field_name: getattr(payload, field_name) for field_name in ALL_RATING_FIELDS
    }
    row = upsert_user_weights(db, current_user.id, weights)
    return {field_name: getattr(row, field_name) for field_name in ALL_RATING_FIELDS}

