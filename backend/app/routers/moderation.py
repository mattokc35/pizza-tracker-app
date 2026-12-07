import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import require_moderator
from app.crud import list_pending_flags
from app.database import get_db
from app.models import (
    FlagStatus,
    ModerationAction,
    ModerationActionType,
    Rating,
    RatingFlag,
    User,
)
from app.schemas import (
    FlagQueueListOut,
    ModerationActionOut,
    ResolveFlagRequest,
)

router = APIRouter(prefix="/moderation", tags=["moderation"])


@router.get("/flags", response_model=FlagQueueListOut)
def list_flags(
    status: FlagStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_moderator),
):
    """Admin/moderator-only flag queue. Defaults to no status filter;
    typically called with ?status=pending for the active review queue."""
    items, total = list_pending_flags(
        db, status.value if status else None, page, page_size
    )
    return FlagQueueListOut(items=items, total=total)


@router.post("/flags/{flag_id}/resolve", response_model=ModerationActionOut)
def resolve_flag(
    flag_id: uuid.UUID,
    payload: ResolveFlagRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_moderator),
):
    """Admin/moderator-only: dismiss a flag, or delete the flagged rating.
    Either path updates the flag's status and writes an audit log row."""
    flag = db.get(RatingFlag, flag_id)
    if flag is None:
        raise HTTPException(status_code=404, detail="Flag not found")
    if flag.status != FlagStatus.pending:
        raise HTTPException(status_code=409, detail="Flag already resolved")

    if payload.action == "dismiss":
        flag.status = FlagStatus.dismissed
        action_type = ModerationActionType.dismiss_flag
        target_type, target_id = "rating_flag", flag.id
    elif payload.action == "delete_rating":
        flag.status = FlagStatus.actioned
        rating = db.get(Rating, flag.rating_id)
        if rating is not None:
            db.delete(rating)
        action_type = ModerationActionType.delete_rating
        target_type, target_id = "rating", flag.rating_id
    else:
        raise HTTPException(
            status_code=422, detail="action must be 'dismiss' or 'delete_rating'"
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
