"""Query helpers, including computed-aggregate-rating logic.

Aggregate ratings are intentionally never stored: they're computed here by
averaging all of a slice's (or pizzeria's) individual rating attribute
columns and then averaging those per-rating means together.
"""
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

# Only columns that are always populated are used for the "overall" average,
# so a rating missing the optional reheat_quality/speed_of_service fields
# doesn't skew results toward/away from those attributes.
from app.models import ALL_RATING_FIELDS, REQUIRED_RATING_FIELDS, Rating, Slice


def _rating_overall_expression():
    """SQL expression computing the mean of a single rating row's required
    attribute columns."""
    total = sum(getattr(Rating, field) for field in REQUIRED_RATING_FIELDS)
    return total / float(len(REQUIRED_RATING_FIELDS))


def compute_rating_overall(rating: Rating) -> float:
    """Python-side equivalent of ``_rating_overall_expression`` for a single
    already-loaded Rating instance (used by unit tests and in-memory calcs)."""
    values = [getattr(rating, field) for field in REQUIRED_RATING_FIELDS]
    return sum(values) / len(values)


def compute_slice_average_rating(db: Session, slice_id: uuid.UUID) -> float | None:
    """Average of a slice's ratings' overall scores, or None if no ratings."""
    overall_expr = _rating_overall_expression()
    result = db.execute(
        select(func.avg(overall_expr)).where(Rating.slice_id == slice_id)
    ).scalar_one_or_none()
    return float(result) if result is not None else None


def compute_pizzeria_average_rating(
    db: Session, pizzeria_id: uuid.UUID
) -> float | None:
    """Average rating across every slice belonging to a pizzeria."""
    overall_expr = _rating_overall_expression()
    result = db.execute(
        select(func.avg(overall_expr))
        .select_from(Rating)
        .join(Slice, Slice.id == Rating.slice_id)
        .where(Slice.pizzeria_id == pizzeria_id)
    ).scalar_one_or_none()
    return float(result) if result is not None else None


__all__ = [
    "ALL_RATING_FIELDS",
    "REQUIRED_RATING_FIELDS",
    "compute_rating_overall",
    "compute_slice_average_rating",
    "compute_pizzeria_average_rating",
]
