"""Query helpers, including computed-aggregate-rating logic.

Aggregate ratings are intentionally never stored: they're computed here by
averaging all of a slice's (or pizzeria's) individual rating attribute
columns and then averaging those per-rating means together.
"""
import uuid

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.geocoding import haversine_distance_miles

# Only columns that are always populated are used for the "overall" average,
# so a rating missing the optional reheat_quality/speed_of_service fields
# doesn't skew results toward/away from those attributes.
from app.models import ALL_RATING_FIELDS, REQUIRED_RATING_FIELDS, Pizzeria, Rating, Slice

MILES_TO_METERS = 1609.344


def _pizzeria_to_dict(
    pizzeria: Pizzeria,
    distance_miles: float | None = None,
    average_rating: float | None = None,
) -> dict:
    return {
        "id": pizzeria.id,
        "name": pizzeria.name,
        "address": pizzeria.address,
        "lat": pizzeria.lat,
        "lng": pizzeria.lng,
        "created_by": pizzeria.created_by,
        "created_at": pizzeria.created_at,
        "updated_at": pizzeria.updated_at,
        "distance_miles": distance_miles,
        "average_rating": average_rating,
    }


def list_pizzerias_near(
    db: Session,
    lat: float,
    lng: float,
    radius_miles: float,
    page: int,
    page_size: int,
) -> tuple[list[dict], int]:
    """Pizzerias within ``radius_miles`` of (lat, lng), sorted nearest-first.

    Uses a real PostGIS geo-query (ST_DWithin/ST_Distance over the
    generated ``location`` geography column — see the Phase 2 Alembic
    migration) when running against Postgres. Falls back to a pure-Python
    haversine calculation over in-memory rows for any other SQL dialect
    (namely the SQLite in-memory DB used by the test suite), so tests don't
    require a real Postgres+PostGIS instance.
    """
    dialect = db.get_bind().dialect.name

    if dialect == "postgresql":
        radius_meters = radius_miles * MILES_TO_METERS
        where_sql = (
            "location IS NOT NULL AND ST_DWithin("
            "location, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography, "
            ":radius_meters)"
        )
        params = {"lat": lat, "lng": lng, "radius_meters": radius_meters}

        total = db.execute(
            text(f"SELECT COUNT(*) FROM pizzerias WHERE {where_sql}"), params
        ).scalar_one()

        rows = (
            db.execute(
                text(
                    "SELECT id, name, address, lat, lng, created_by, created_at, "
                    "updated_at, ST_Distance("
                    "location, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography"
                    ") / :meters_per_mile AS distance_miles "
                    f"FROM pizzerias WHERE {where_sql} "
                    "ORDER BY distance_miles ASC OFFSET :offset LIMIT :limit"
                ),
                {
                    **params,
                    "meters_per_mile": MILES_TO_METERS,
                    "offset": (page - 1) * page_size,
                    "limit": page_size,
                },
            )
            .mappings()
            .all()
        )
        items = [dict(row) for row in rows]
        ratings = compute_average_ratings_for_pizzerias(
            db, [item["id"] for item in items]
        )
        for item in items:
            item["average_rating"] = ratings.get(item["id"])
        return items, total

    # Non-Postgres fallback (e.g. SQLite tests): compute in Python.
    candidates = (
        db.query(Pizzeria)
        .filter(Pizzeria.lat.isnot(None), Pizzeria.lng.isnot(None))
        .all()
    )
    nearby = []
    for pizzeria in candidates:
        distance = haversine_distance_miles(lat, lng, pizzeria.lat, pizzeria.lng)
        if distance <= radius_miles:
            nearby.append((distance, pizzeria))
    nearby.sort(key=lambda pair: pair[0])
    total = len(nearby)
    start = (page - 1) * page_size
    page_items = nearby[start : start + page_size]
    ratings = compute_average_ratings_for_pizzerias(
        db, [pizzeria.id for _, pizzeria in page_items]
    )
    return [
        _pizzeria_to_dict(
            pizzeria, distance_miles=distance, average_rating=ratings.get(pizzeria.id)
        )
        for distance, pizzeria in page_items
    ], total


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


def compute_average_ratings_for_pizzerias(
    db: Session, pizzeria_ids: list[uuid.UUID]
) -> dict[uuid.UUID, float]:
    """Bulk version of ``compute_pizzeria_average_rating``: one grouped query
    instead of one query per pizzeria, used by list endpoints (e.g. the map
    view, which needs a rating badge per pin) to avoid N+1 queries."""
    if not pizzeria_ids:
        return {}
    overall_expr = _rating_overall_expression()
    rows = db.execute(
        select(Slice.pizzeria_id, func.avg(overall_expr))
        .select_from(Rating)
        .join(Slice, Slice.id == Rating.slice_id)
        .where(Slice.pizzeria_id.in_(pizzeria_ids))
        .group_by(Slice.pizzeria_id)
    ).all()
    return {pizzeria_id: float(avg) for pizzeria_id, avg in rows if avg is not None}


__all__ = [
    "ALL_RATING_FIELDS",
    "REQUIRED_RATING_FIELDS",
    "compute_rating_overall",
    "compute_slice_average_rating",
    "compute_pizzeria_average_rating",
    "compute_average_ratings_for_pizzerias",
    "list_pizzerias_near",
]
