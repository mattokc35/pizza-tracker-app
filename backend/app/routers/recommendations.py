from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth import get_or_create_current_user
from app.crud import compute_pizzeria_average_rating
from app.database import get_db
from app.models import User
from app.recommendations import get_recommendations
from app.schemas import RecommendationListOut, RecommendationOut

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.get("", response_model=RecommendationListOut)
def list_recommendations(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_or_create_current_user),
):
    """The current user's personalized "For You" feed: pizzerias they
    haven't rated yet, ranked by a hybrid of collaborative filtering
    ("users like you") and their own per-attribute weighted preferences,
    falling back to weighted-attribute-only scoring when there isn't
    enough data for collaborative filtering yet (cold start) — see
    app/recommendations.py for the full algorithm."""
    recommendations = get_recommendations(db, current_user.id, limit=limit)
    items = [
        RecommendationOut(
            id=rec.pizzeria.id,
            name=rec.pizzeria.name,
            address=rec.pizzeria.address,
            lat=rec.pizzeria.lat,
            lng=rec.pizzeria.lng,
            average_rating=compute_pizzeria_average_rating(db, rec.pizzeria.id),
            personalized_score=rec.personalized_score,
            method=rec.method,
            attribute_score=rec.attribute_score,
            collaborative_score=rec.collaborative_score,
        )
        for rec in recommendations
    ]
    method_summary = (
        "collaborative"
        if any(item.method == "collaborative" for item in items)
        else "weighted_fallback"
    )
    return RecommendationListOut(items=items, method_summary=method_summary)
