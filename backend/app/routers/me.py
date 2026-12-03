from fastapi import APIRouter, Depends

from app.auth import get_or_create_current_user
from app.models import User
from app.schemas import UserOut

router = APIRouter(tags=["me"])


@router.get("/me", response_model=UserOut)
def read_current_user(current_user: User = Depends(get_or_create_current_user)):
    """Return (and lazily create) the DB user matching the caller's JWT."""
    return current_user
