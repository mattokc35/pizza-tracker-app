"""Query helpers, including computed-aggregate-rating logic.

Aggregate ratings are intentionally never stored: they're computed here by
averaging all of a slice's (or pizzeria's) individual rating attribute
columns and then averaging those per-rating means together.
"""
import re
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.config import settings
from app.geocoding import haversine_distance_miles

# Only columns that are always populated are used for the "overall" average,
# so a rating missing the optional reheat_quality/speed_of_service fields
# doesn't skew results toward/away from those attributes.
from app.models import (
    ALL_RATING_FIELDS,
    DELETED_USER_PLACEHOLDER_AUTH0_SUB,
    DELETED_USER_PLACEHOLDER_EMAIL,
    DELETED_USER_PLACEHOLDER_ID,
    DELETED_USER_PLACEHOLDER_USERNAME,
    PIZZA_IMPORTER_BOT_AUTH0_SUB,
    PIZZA_IMPORTER_BOT_EMAIL,
    PIZZA_IMPORTER_BOT_ID,
    PIZZA_IMPORTER_BOT_USERNAME,
    REQUIRED_RATING_FIELDS,
    ConciergeConversation,
    ConciergeMessage,
    ModerationAction,
    Photo,
    PhotoFlag,
    Pizzeria,
    Rating,
    RatingFlag,
    Slice,
    User,
    UserAttributeWeight,
    UserRole,
)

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
    "compute_user_profile_stats",
    "normalize_username_candidate",
    "unique_username",
    "list_pending_flags",
    "list_pending_photo_flags",
]


# Thresholds for the (deliberately simple, on-the-fly computed, no stored
# stat columns) profile badges. Tunable without any migration.
TOP_REVIEWER_RANK = 3  # top-N reviewers by rating count earn "Top Reviewer"
PROLIFIC_REVIEWER_MIN_RATINGS = 10
PIZZA_EXPLORER_MIN_PIZZERIAS = 5


def compute_user_profile_stats(db: Session, user: User) -> dict:
    """Public profile stats + badges for ``user``, computed on the fly from
    ratings/pizzerias (consistent with the rating-aggregate convention: no
    stored/cached stat columns)."""
    rating_count = (
        db.query(func.count(Rating.id)).filter(Rating.user_id == user.id).scalar()
        or 0
    )
    pizzerias_rated_count = (
        db.query(func.count(func.distinct(Slice.pizzeria_id)))
        .select_from(Rating)
        .join(Slice, Slice.id == Rating.slice_id)
        .filter(Rating.user_id == user.id)
        .scalar()
        or 0
    )

    badges: list[str] = []
    if rating_count > 0:
        # Rank by rating count across all users (ties share the rank), to
        # decide the "Top Reviewer" badge.
        rows = (
            db.query(Rating.user_id, func.count(Rating.id).label("count"))
            .group_by(Rating.user_id)
            .order_by(func.count(Rating.id).desc())
            .all()
        )
        distinct_counts = sorted({count for _, count in rows}, reverse=True)
        if rating_count in distinct_counts[:TOP_REVIEWER_RANK]:
            badges.append("Top Reviewer")
    if rating_count >= PROLIFIC_REVIEWER_MIN_RATINGS:
        badges.append("Prolific Reviewer")
    if pizzerias_rated_count >= PIZZA_EXPLORER_MIN_PIZZERIAS:
        badges.append("Pizza Explorer")

    return {
        "username": user.username,
        "name": user.name,
        "role": user.role,
        "created_at": user.created_at,
        "rating_count": rating_count,
        "pizzerias_rated_count": pizzerias_rated_count,
        "badges": badges,
    }


_USERNAME_INVALID_CHARS = re.compile(r"[^a-z0-9_]+")


def normalize_username_candidate(raw: str) -> str:
    """Slugify an Auth0 nickname/email-local-part into a username-safe
    string: lowercase, ``[a-z0-9_]`` only, collapsed/trimmed underscores.
    Falls back to "user" if nothing usable remains (e.g. an all-emoji
    nickname), so callers always get a non-empty candidate to dedupe."""
    candidate = _USERNAME_INVALID_CHARS.sub("_", raw.strip().lower()).strip("_")
    return candidate or "user"


def unique_username(
    db: Session, candidate: str, *, exclude_user_id: uuid.UUID | None = None
) -> str:
    """Return ``candidate``, or ``candidate2``/``candidate3``/... if it (or
    those) already belong to another user."""
    username = candidate
    suffix = 1
    while True:
        query = db.query(User).filter(User.username == username)
        if exclude_user_id is not None:
            query = query.filter(User.id != exclude_user_id)
        if query.one_or_none() is None:
            return username
        suffix += 1
        username = f"{candidate}{suffix}"


def list_pending_flags(
    db: Session, status_filter: str | None, page: int, page_size: int
) -> tuple[list[RatingFlag], int]:
    """Moderation queue: flags optionally filtered by status, newest first."""
    query = db.query(RatingFlag)
    if status_filter is not None:
        query = query.filter(RatingFlag.status == status_filter)
    total = query.count()
    items = (
        query.order_by(RatingFlag.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def list_pending_photo_flags(
    db: Session, status_filter: str | None, page: int, page_size: int
) -> tuple[list[PhotoFlag], int]:
    """Photo moderation queue: flags optionally filtered by status, newest
    first. Mirrors list_pending_flags for rating flags."""
    query = db.query(PhotoFlag)
    if status_filter is not None:
        query = query.filter(PhotoFlag.status == status_filter)
    total = query.count()
    items = (
        query.order_by(PhotoFlag.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


# ---------------------------------------------------------------------------
# Account deletion / data retention (Phase 7 — Privacy & Hardening)
# ---------------------------------------------------------------------------
def ensure_deleted_user_placeholder(db: Session) -> User:
    """Get-or-create the single system "Deleted User" row that deleted
    accounts' content gets reassigned to (see anonymize_and_delete_user).
    Normally seeded once by Alembic migration 0009; this is a defensive
    fallback (e.g. a test DB created via Base.metadata.create_all rather
    than migrations) so the reassignment never hard-fails because the row
    is missing."""
    placeholder = db.get(User, DELETED_USER_PLACEHOLDER_ID)
    if placeholder is not None:
        return placeholder

    placeholder = User(
        id=DELETED_USER_PLACEHOLDER_ID,
        auth0_sub=DELETED_USER_PLACEHOLDER_AUTH0_SUB,
        username=DELETED_USER_PLACEHOLDER_USERNAME,
        name="Deleted User",
        email=DELETED_USER_PLACEHOLDER_EMAIL,
        username_edited=True,
        name_edited=True,
    )
    db.add(placeholder)
    db.flush()
    return placeholder


# ---------------------------------------------------------------------------
# Google Places backfill (Phase 9 — Media/Intelligence)
# ---------------------------------------------------------------------------
def ensure_importer_bot_user(db: Session) -> User:
    """Get-or-create the single system "importer bot" row that
    scripts/import_places_backfill.py attributes every imported
    pizzeria/photo to. Normally seeded once by Alembic migration 0010;
    this is a defensive fallback (e.g. a test DB created via
    Base.metadata.create_all rather than migrations) so the import
    never hard-fails because the row is missing -- mirrors
    ensure_deleted_user_placeholder above."""
    bot = db.get(User, PIZZA_IMPORTER_BOT_ID)
    if bot is not None:
        return bot

    bot = User(
        id=PIZZA_IMPORTER_BOT_ID,
        auth0_sub=PIZZA_IMPORTER_BOT_AUTH0_SUB,
        username=PIZZA_IMPORTER_BOT_USERNAME,
        name="Pizza Importer Bot",
        email=PIZZA_IMPORTER_BOT_EMAIL,
        username_edited=True,
        name_edited=True,
        role=UserRole.admin,
    )
    db.add(bot)
    db.flush()
    return bot


def _reassign_flags_avoiding_unique_conflict(
    db: Session, flags: list, *, foreign_key_attr: str, placeholder_id: uuid.UUID
) -> None:
    """Reassign a list of RatingFlag/PhotoFlag rows' ``flagged_by`` to the
    placeholder user, deleting a flag instead whenever the placeholder has
    already flagged the same target (both tables have a unique constraint
    on (target_id, flagged_by), which a second deleted user's flag on the
    same target would otherwise violate)."""
    seen_targets: set[uuid.UUID] = set()
    target_attr = "rating_id" if hasattr(flags[0], "rating_id") else "photo_id"
    for flag in flags:
        target_id = getattr(flag, target_attr)
        if target_id in seen_targets:
            db.delete(flag)
            continue
        # Does the placeholder already have a flag on this same target
        # (from a *previously* deleted user)? Delete this one rather than
        # violate the unique constraint.
        existing = (
            db.query(type(flag))
            .filter(
                getattr(type(flag), target_attr) == target_id,
                getattr(type(flag), foreign_key_attr) == placeholder_id,
            )
            .one_or_none()
        )
        if existing is not None:
            db.delete(flag)
            continue
        setattr(flag, foreign_key_attr, placeholder_id)
        seen_targets.add(target_id)


def anonymize_and_delete_user(db: Session, user: User) -> None:
    """Account deletion ("right to be forgotten" — DELETE /me):
    - Reassigns everything the user authored (pizzerias/slices created,
      ratings, photos, flags, moderation actions) to the system "Deleted
      User" placeholder, so aggregate scores/photo galleries/audit trails
      survive even once this user's own row is purged.
    - Anonymizes directly-identifying profile fields (email/name/username)
      immediately. ``auth0_sub`` is intentionally left as-is so a repeat
      login with the same Auth0 identity is recognized and rejected (see
      app.auth.get_or_create_current_user) rather than silently creating a
      brand new account; it is erased for good when the row is purged.
    - Sets deleted_at/purge_after so the scheduled
      app.tasks.purge_expired_deleted_users job hard-deletes this row
      after settings.account_deletion_retention_days.

    Idempotent is not required: routers/me.py only calls this once, for a
    user that isn't already deleted."""
    placeholder = ensure_deleted_user_placeholder(db)

    db.query(Pizzeria).filter(Pizzeria.created_by == user.id).update(
        {"created_by": placeholder.id}
    )
    db.query(Slice).filter(Slice.created_by == user.id).update(
        {"created_by": placeholder.id}
    )
    db.query(Rating).filter(Rating.user_id == user.id).update(
        {"user_id": placeholder.id}
    )
    db.query(Photo).filter(Photo.uploaded_by == user.id).update(
        {"uploaded_by": placeholder.id}
    )
    # Flags/moderation actions are reassigned (not deleted) so the
    # moderation audit trail is preserved; resolved_by has no unique
    # constraint so it can be bulk-updated directly.
    db.query(RatingFlag).filter(RatingFlag.resolved_by == user.id).update(
        {"resolved_by": placeholder.id}
    )
    db.query(PhotoFlag).filter(PhotoFlag.resolved_by == user.id).update(
        {"resolved_by": placeholder.id}
    )
    db.query(ModerationAction).filter(ModerationAction.actor_id == user.id).update(
        {"actor_id": placeholder.id}
    )

    # Personal-only data (not aggregate/shared, unlike ratings/photos above)
    # is deleted outright rather than reassigned to the placeholder — a
    # deleted user's private concierge chat history and preference weights
    # serve no purpose once anonymized, and reassigning them to the shared
    # placeholder would mix different users' private data together.
    db.query(UserAttributeWeight).filter(
        UserAttributeWeight.user_id == user.id
    ).delete()
    conversation_ids = [
        row[0]
        for row in db.query(ConciergeConversation.id)
        .filter(ConciergeConversation.user_id == user.id)
        .all()
    ]
    if conversation_ids:
        db.query(ConciergeMessage).filter(
            ConciergeMessage.conversation_id.in_(conversation_ids)
        ).delete(synchronize_session=False)
        db.query(ConciergeConversation).filter(
            ConciergeConversation.id.in_(conversation_ids)
        ).delete(synchronize_session=False)

    rating_flags = (
        db.query(RatingFlag).filter(RatingFlag.flagged_by == user.id).all()
    )
    if rating_flags:
        _reassign_flags_avoiding_unique_conflict(
            db,
            rating_flags,
            foreign_key_attr="flagged_by",
            placeholder_id=placeholder.id,
        )
    photo_flags = db.query(PhotoFlag).filter(PhotoFlag.flagged_by == user.id).all()
    if photo_flags:
        _reassign_flags_avoiding_unique_conflict(
            db,
            photo_flags,
            foreign_key_attr="flagged_by",
            placeholder_id=placeholder.id,
        )

    now = datetime.now(timezone.utc)
    anon_suffix = user.id.hex
    user.name = None
    user.name_edited = True
    user.username = f"deleted_user_{anon_suffix}"
    user.username_edited = True
    user.email = f"deleted-{anon_suffix}@deleted.invalid"
    user.deleted_at = now
    user.purge_after = now + timedelta(days=settings.account_deletion_retention_days)
    db.add(user)
    db.commit()


def export_user_data(db: Session, user: User) -> dict:
    """Data export (GET /me/export): everything this user has authored or
    that otherwise identifies them, for their own download (GDPR/CCPA-style
    data portability)."""
    ratings = db.query(Rating).filter(Rating.user_id == user.id).all()
    pizzerias_created = (
        db.query(Pizzeria).filter(Pizzeria.created_by == user.id).all()
    )
    slices_created = db.query(Slice).filter(Slice.created_by == user.id).all()
    photos = db.query(Photo).filter(Photo.uploaded_by == user.id).all()
    weights = db.get(UserAttributeWeight, user.id)
    conversations = (
        db.query(ConciergeConversation)
        .filter(ConciergeConversation.user_id == user.id)
        .all()
    )

    return {
        "profile": {
            "id": str(user.id),
            "username": user.username,
            "name": user.name,
            "email": user.email,
            "role": user.role.value,
            "created_at": user.created_at.isoformat(),
        },
        "ratings": [
            {
                "id": str(rating.id),
                "slice_id": str(rating.slice_id),
                "notes": rating.notes,
                "created_at": rating.created_at.isoformat(),
                **{field: getattr(rating, field) for field in ALL_RATING_FIELDS},
            }
            for rating in ratings
        ],
        "pizzerias_created": [
            {
                "id": str(pizzeria.id),
                "name": pizzeria.name,
                "address": pizzeria.address,
                "created_at": pizzeria.created_at.isoformat(),
            }
            for pizzeria in pizzerias_created
        ],
        "slices_created": [
            {
                "id": str(slice_.id),
                "pizzeria_id": str(slice_.pizzeria_id),
                "style_name": slice_.style_name,
                "created_at": slice_.created_at.isoformat(),
            }
            for slice_ in slices_created
        ],
        "photos": [
            {
                "id": str(photo.id),
                "rating_id": str(photo.rating_id),
                "status": photo.status.value,
                "cdn_url": photo.cdn_url,
                "created_at": photo.created_at.isoformat(),
            }
            for photo in photos
        ],
        "concierge_conversations": [
            {
                "id": str(conversation.id),
                "created_at": conversation.created_at.isoformat(),
                "messages": [
                    {
                        "role": message.role.value,
                        "content": message.content,
                        "created_at": message.created_at.isoformat(),
                    }
                    for message in conversation.messages
                ],
            }
            for conversation in conversations
        ],
        "attribute_weights": (
            {field: getattr(weights, field) for field in ALL_RATING_FIELDS}
            if weights is not None
            else None
        ),
    }
