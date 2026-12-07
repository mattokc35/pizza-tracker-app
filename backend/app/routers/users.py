import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.crud import compute_user_profile_stats
from app.database import get_db
from app.models import ModerationAction, ModerationActionType, User
from app.schemas import UserOut, UserProfileOut, UserRoleUpdate

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/{username}", response_model=UserProfileOut)
def read_user_profile(username: str, db: Session = Depends(get_db)):
    """Public profile: username, join date, rating/submission stats and
    badges. No auth required, no PII (auth0_sub/email) exposed."""
    user = db.query(User).filter(User.username == username).one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return compute_user_profile_stats(db, user)


@router.patch("/{user_id}/role", response_model=UserOut)
def update_user_role(
    user_id: uuid.UUID,
    payload: UserRoleUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    """Admin-only: promote/demote a user's role. Writes an audit log row."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    previous_role = user.role
    user.role = payload.role
    db.add(user)
    db.add(
        ModerationAction(
            actor_id=current_admin.id,
            action=ModerationActionType.change_role,
            target_type="user",
            target_id=user.id,
            notes=f"role: {previous_role.value} -> {payload.role.value}",
        )
    )
    db.commit()
    db.refresh(user)
    return user
