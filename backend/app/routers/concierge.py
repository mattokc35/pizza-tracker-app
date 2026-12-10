import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_or_create_current_user
from app.concierge.service import ConciergeRateLimitExceeded, send_message
from app.database import get_db
from app.models import ConciergeConversation, User
from app.schemas import (
    ConciergeConversationDetailOut,
    ConciergeConversationListOut,
    ConciergeMessageIn,
    ConciergeMessageOut,
    ConciergeResultCardOut,
)

router = APIRouter(prefix="/concierge", tags=["concierge"])


@router.post("/messages", response_model=ConciergeMessageOut)
def post_message(
    payload: ConciergeMessageIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_or_create_current_user),
):
    """Send a message to the AI Concierge, optionally continuing an
    existing conversation. Runs the LLM<->tool-calling loop (see
    app/concierge/service.py) and returns the assistant's reply plus any
    structured pizzeria result cards. Rate-limited per user (see
    app.config.settings.concierge_rate_limit_per_minute/day)."""
    try:
        result = send_message(db, current_user, payload.conversation_id, payload.message)
    except ConciergeRateLimitExceeded as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc

    return ConciergeMessageOut(
        conversation_id=result.conversation_id,
        reply=result.reply,
        results=[ConciergeResultCardOut(**item) for item in result.results],
    )


@router.get("/conversations", response_model=ConciergeConversationListOut)
def list_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_or_create_current_user),
):
    """The current user's concierge conversations, most recently updated
    first."""
    conversations = (
        db.query(ConciergeConversation)
        .filter(ConciergeConversation.user_id == current_user.id)
        .order_by(ConciergeConversation.updated_at.desc())
        .all()
    )
    return ConciergeConversationListOut(items=conversations)


@router.get(
    "/conversations/{conversation_id}", response_model=ConciergeConversationDetailOut
)
def get_conversation(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_or_create_current_user),
):
    conversation = db.get(ConciergeConversation, conversation_id)
    if conversation is None or conversation.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation
