"""Hybrid recommendation engine (Phase 5 — Intelligence).

Two signals, blended:

1. **Personalized weighted-attribute scoring** — a user's per-attribute
   importance weights (see app.models.UserAttributeWeight) combined with
   each pizzeria's live-computed per-attribute averages. Always available
   (even for a brand-new user: an all-default-weight user degenerates to
   an unweighted average, i.e. the same "overall" score used everywhere
   else).
2. **Collaborative filtering ("users like you")** — user-user Pearson
   correlation over each pair's commonly-rated slices' overall scores.
   Precomputed periodically into a cache (see app.tasks and
   app.celery_app's beat schedule) and read here; recomputed live as a
   bounded fallback on a cache miss.

Cold-start: when a user doesn't have enough of their own ratings, or not
enough qualifying similar users, collaborative filtering is skipped
entirely and recommendations fall back to weighted-attribute scoring alone
(``method="weighted_fallback"`` instead of ``"collaborative"``).

Per-attribute/per-pizzeria averages here are computed live, same as
app/crud.py's rating aggregates — nothing here is stored as a new "rating"
column. Only the similarity *graph* (expensive, safely recomputable) is
cached, via app/cache.py.
"""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.cache import get_cache_client
from app.config import settings
from app.models import ALL_RATING_FIELDS, Pizzeria, Rating, Slice, UserAttributeWeight

_DEFAULT_WEIGHT = 5
# Blend ratio once collaborative filtering qualifies: collaborative signal
# weighted more heavily than the attribute signal, since it reflects
# actual taste overlap with similar users rather than a single user's own
# stated preferences.
_COLLABORATIVE_BLEND = 0.6
_ATTRIBUTE_BLEND = 1.0 - _COLLABORATIVE_BLEND

_SIMILARITY_CACHE_KEY_PREFIX = "cf:neighbors:"


# ---------------------------------------------------------------------------
# Per-user attribute weights
# ---------------------------------------------------------------------------
def get_user_weights(db: Session, user_id: uuid.UUID) -> dict[str, int]:
    """Returns ``user_id``'s per-attribute weights, or the neutral default
    (5 for every attribute) if they haven't customized any yet."""
    row = db.get(UserAttributeWeight, user_id)
    if row is None:
        return {field_name: _DEFAULT_WEIGHT for field_name in ALL_RATING_FIELDS}
    return {field_name: getattr(row, field_name) for field_name in ALL_RATING_FIELDS}


def upsert_user_weights(
    db: Session, user_id: uuid.UUID, weights: dict[str, int]
) -> UserAttributeWeight:
    row = db.get(UserAttributeWeight, user_id)
    if row is None:
        row = UserAttributeWeight(user_id=user_id)
    for field_name, value in weights.items():
        setattr(row, field_name, value)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


# ---------------------------------------------------------------------------
# Personalized weighted-attribute scoring
# ---------------------------------------------------------------------------
def compute_attribute_averages_for_pizzerias(
    db: Session, pizzeria_ids: list[uuid.UUID]
) -> dict[uuid.UUID, dict[str, float]]:
    """For each pizzeria, the live average of every attribute column across
    all of its slices' ratings (NULLs, e.g. unset reheat_quality, are
    skipped by SQL AVG automatically). A pizzeria with no ratings at all is
    simply absent from the result."""
    if not pizzeria_ids:
        return {}
    avg_columns = [func.avg(getattr(Rating, f)) for f in ALL_RATING_FIELDS]
    rows = db.execute(
        select(Slice.pizzeria_id, *avg_columns)
        .select_from(Rating)
        .join(Slice, Slice.id == Rating.slice_id)
        .where(Slice.pizzeria_id.in_(pizzeria_ids))
        .group_by(Slice.pizzeria_id)
    ).all()
    result: dict[uuid.UUID, dict[str, float]] = {}
    for row in rows:
        pizzeria_id = row[0]
        averages = {
            field_name: float(value)
            for field_name, value in zip(ALL_RATING_FIELDS, row[1:])
            if value is not None
        }
        result[pizzeria_id] = averages
    return result


def weighted_attribute_score(
    weights: dict[str, int], attribute_averages: dict[str, float]
) -> float | None:
    """Weighted mean of ``attribute_averages`` using ``weights``, limited to
    attributes that actually have data (renormalizing the weight total over
    just those), so a pizzeria missing e.g. reheat_quality data isn't
    penalized for it. Returns None if no attributes overlap (no rating
    data at all for this pizzeria)."""
    present_fields = [f for f in ALL_RATING_FIELDS if f in attribute_averages]
    if not present_fields:
        return None
    total_weight = sum(weights.get(f, _DEFAULT_WEIGHT) for f in present_fields)
    if total_weight <= 0:
        # Every relevant attribute was zeroed out ("I don't care about any
        # of this") — fall back to an unweighted average rather than
        # dividing by zero / returning a meaningless score.
        return sum(attribute_averages[f] for f in present_fields) / len(present_fields)
    return (
        sum(
            weights.get(f, _DEFAULT_WEIGHT) * attribute_averages[f]
            for f in present_fields
        )
        / total_weight
    )


def compute_personalized_attribute_scores_for_pizzerias(
    db: Session, weights: dict[str, int], pizzeria_ids: list[uuid.UUID]
) -> dict[uuid.UUID, float]:
    averages = compute_attribute_averages_for_pizzerias(db, pizzeria_ids)
    scores = {}
    for pizzeria_id, attribute_averages in averages.items():
        score = weighted_attribute_score(weights, attribute_averages)
        if score is not None:
            scores[pizzeria_id] = score
    return scores


# ---------------------------------------------------------------------------
# Collaborative filtering: user-user Pearson similarity
# ---------------------------------------------------------------------------
def _rating_overall_expression():
    from app.models import REQUIRED_RATING_FIELDS

    total = sum(getattr(Rating, f) for f in REQUIRED_RATING_FIELDS)
    return total / float(len(REQUIRED_RATING_FIELDS))


def build_user_slice_vectors(db: Session) -> dict[uuid.UUID, dict[uuid.UUID, float]]:
    """Every user's average "overall" score per slice they've rated (a user
    may rate the same slice more than once, e.g. on a repeat visit — those
    are averaged together so repeat visits don't over-weight a pair's
    similarity). Used as the basis for Pearson similarity between users."""
    overall_expr = _rating_overall_expression()
    rows = db.execute(
        select(Rating.user_id, Rating.slice_id, func.avg(overall_expr)).group_by(
            Rating.user_id, Rating.slice_id
        )
    ).all()
    vectors: dict[uuid.UUID, dict[uuid.UUID, float]] = {}
    for user_id, slice_id, avg_overall in rows:
        vectors.setdefault(user_id, {})[slice_id] = float(avg_overall)
    return vectors


def pearson_similarity(
    vec_a: dict[uuid.UUID, float], vec_b: dict[uuid.UUID, float]
) -> tuple[float, int]:
    """Pearson correlation between two users' slice-rating vectors, limited
    to slices both rated. Returns (similarity, n_shared); similarity is 0.0
    when fewer than 2 shared slices, or either vector has zero variance
    (undefined correlation), rather than raising."""
    shared = [s for s in vec_a if s in vec_b]
    n = len(shared)
    if n < 2:
        return 0.0, n

    a_values = [vec_a[s] for s in shared]
    b_values = [vec_b[s] for s in shared]
    mean_a = sum(a_values) / n
    mean_b = sum(b_values) / n

    numerator = sum((a - mean_a) * (b - mean_b) for a, b in zip(a_values, b_values))
    denom_a = math.sqrt(sum((a - mean_a) ** 2 for a in a_values))
    denom_b = math.sqrt(sum((b - mean_b) ** 2 for b in b_values))
    if denom_a == 0 or denom_b == 0:
        return 0.0, n
    return numerator / (denom_a * denom_b), n


@dataclass
class Neighbor:
    user_id: uuid.UUID
    similarity: float
    n_shared: int


def compute_neighbors_for_user(
    db: Session,
    user_id: uuid.UUID,
    vectors: dict[uuid.UUID, dict[uuid.UUID, float]] | None = None,
    limit: int | None = None,
) -> list[Neighbor]:
    """Live computation of ``user_id``'s most-similar users (unfiltered by
    the cold-start thresholds — that's applied by the caller). Pass a
    precomputed ``vectors`` dict (see build_user_slice_vectors) to avoid
    rebuilding it for every user, e.g. from the periodic cache-refresh
    task."""
    if vectors is None:
        vectors = build_user_slice_vectors(db)
    own_vector = vectors.get(user_id)
    if not own_vector:
        return []
    limit = limit or settings.cf_neighbors_per_user

    neighbors = []
    for other_id, other_vector in vectors.items():
        if other_id == user_id:
            continue
        similarity, n_shared = pearson_similarity(own_vector, other_vector)
        if n_shared == 0:
            continue
        neighbors.append(
            Neighbor(user_id=other_id, similarity=similarity, n_shared=n_shared)
        )

    neighbors.sort(key=lambda n: n.similarity, reverse=True)
    return neighbors[:limit]


def _cache_key(user_id: uuid.UUID) -> str:
    return f"{_SIMILARITY_CACHE_KEY_PREFIX}{user_id}"


def cache_neighbors_for_user(user_id: uuid.UUID, neighbors: list[Neighbor]) -> None:
    get_cache_client().set_json(
        _cache_key(user_id),
        [
            {
                "user_id": str(n.user_id),
                "similarity": n.similarity,
                "n_shared": n.n_shared,
            }
            for n in neighbors
        ],
        ttl_seconds=settings.cf_cache_ttl_seconds,
    )


def get_similar_users(
    db: Session, user_id: uuid.UUID, use_cache: bool = True
) -> list[Neighbor]:
    """Reads ``user_id``'s cached neighbor list (refreshed periodically —
    see app.tasks.recompute_similarity_cache); falls back to a live
    computation on a cache miss so recommendations still work before the
    first periodic run, or for a user the last run didn't cover."""
    if use_cache:
        cached = get_cache_client().get_json(_cache_key(user_id))
        if cached is not None:
            return [
                Neighbor(
                    user_id=uuid.UUID(entry["user_id"]),
                    similarity=entry["similarity"],
                    n_shared=entry["n_shared"],
                )
                for entry in cached
            ]
    return compute_neighbors_for_user(db, user_id)


def qualifying_neighbors(neighbors: list[Neighbor]) -> list[Neighbor]:
    return [
        n
        for n in neighbors
        if n.similarity >= settings.cf_min_similarity
        and n.n_shared >= settings.cf_min_shared_slices
    ]


def compute_user_pizzeria_overall_scores(
    db: Session, user_ids: list[uuid.UUID]
) -> dict[uuid.UUID, dict[uuid.UUID, float]]:
    """For each of ``user_ids``, their average overall score per pizzeria
    (across whichever of that pizzeria's slices they've rated)."""
    if not user_ids:
        return {}
    overall_expr = _rating_overall_expression()
    rows = db.execute(
        select(Rating.user_id, Slice.pizzeria_id, func.avg(overall_expr))
        .select_from(Rating)
        .join(Slice, Slice.id == Rating.slice_id)
        .where(Rating.user_id.in_(user_ids))
        .group_by(Rating.user_id, Slice.pizzeria_id)
    ).all()
    result: dict[uuid.UUID, dict[uuid.UUID, float]] = {}
    for user_id, pizzeria_id, avg_overall in rows:
        result.setdefault(user_id, {})[pizzeria_id] = float(avg_overall)
    return result


def collaborative_scores_for_pizzerias(
    db: Session, neighbors: list[Neighbor]
) -> dict[uuid.UUID, float]:
    """Similarity-weighted average of ``neighbors``' overall scores, per
    pizzeria. Only neighbors with positive similarity contribute (a
    negative/zero correlation carries no "more like this" signal here)."""
    positive_neighbors = [n for n in neighbors if n.similarity > 0]
    if not positive_neighbors:
        return {}
    neighbor_scores = compute_user_pizzeria_overall_scores(
        db, [n.user_id for n in positive_neighbors]
    )
    weighted_totals: dict[uuid.UUID, float] = {}
    weight_totals: dict[uuid.UUID, float] = {}
    for neighbor in positive_neighbors:
        for pizzeria_id, score in neighbor_scores.get(neighbor.user_id, {}).items():
            weighted_totals[pizzeria_id] = (
                weighted_totals.get(pizzeria_id, 0.0) + neighbor.similarity * score
            )
            weight_totals[pizzeria_id] = (
                weight_totals.get(pizzeria_id, 0.0) + neighbor.similarity
            )
    return {
        pizzeria_id: weighted_totals[pizzeria_id] / weight_totals[pizzeria_id]
        for pizzeria_id in weighted_totals
        if weight_totals[pizzeria_id] > 0
    }


# ---------------------------------------------------------------------------
# Hybrid recommendations
# ---------------------------------------------------------------------------
@dataclass
class Recommendation:
    pizzeria: Pizzeria
    personalized_score: float
    method: str  # "collaborative" | "weighted_fallback"
    attribute_score: float | None = None
    collaborative_score: float | None = None


def can_use_collaborative_filtering(
    db: Session, user_id: uuid.UUID, neighbors: list[Neighbor]
) -> bool:
    """The cold-start gate: a user needs enough of their own ratings *and*
    enough qualifying neighbors before collaborative filtering is trusted
    over plain weighted-attribute scoring."""
    own_rating_count = (
        db.query(func.count(Rating.id)).filter(Rating.user_id == user_id).scalar() or 0
    )
    if own_rating_count < settings.cf_min_user_ratings:
        return False
    return len(qualifying_neighbors(neighbors)) >= settings.cf_min_neighbors


def get_recommendations(
    db: Session, user_id: uuid.UUID, limit: int = 20
) -> list[Recommendation]:
    weights = get_user_weights(db, user_id)

    already_rated_pizzeria_ids = {
        row[0]
        for row in db.execute(
            select(Slice.pizzeria_id)
            .select_from(Rating)
            .join(Slice, Slice.id == Rating.slice_id)
            .where(Rating.user_id == user_id)
            .distinct()
        ).all()
    }

    candidate_pizzerias = (
        db.query(Pizzeria)
        .filter(~Pizzeria.id.in_(already_rated_pizzeria_ids))
        .all()
        if already_rated_pizzeria_ids
        else db.query(Pizzeria).all()
    )
    candidate_ids = [p.id for p in candidate_pizzerias]
    if not candidate_ids:
        return []

    attribute_scores = compute_personalized_attribute_scores_for_pizzerias(
        db, weights, candidate_ids
    )

    neighbors = get_similar_users(db, user_id)
    use_collaborative = can_use_collaborative_filtering(db, user_id, neighbors)
    collaborative_scores: dict[uuid.UUID, float] = {}
    if use_collaborative:
        collaborative_scores = collaborative_scores_for_pizzerias(
            db, qualifying_neighbors(neighbors)
        )

    recommendations = []
    for pizzeria in candidate_pizzerias:
        attribute_score = attribute_scores.get(pizzeria.id)
        collaborative_score = (
            collaborative_scores.get(pizzeria.id) if use_collaborative else None
        )

        if collaborative_score is not None:
            if attribute_score is not None:
                personalized_score = (
                    _COLLABORATIVE_BLEND * collaborative_score
                    + _ATTRIBUTE_BLEND * attribute_score
                )
            else:
                personalized_score = collaborative_score
            method = "collaborative"
        elif attribute_score is not None:
            personalized_score = attribute_score
            method = "weighted_fallback"
        else:
            # No rating data for this pizzeria at all — nothing to rank it
            # by, so it's excluded rather than guessed at.
            continue

        recommendations.append(
            Recommendation(
                pizzeria=pizzeria,
                personalized_score=personalized_score,
                method=method,
                attribute_score=attribute_score,
                collaborative_score=collaborative_score,
            )
        )

    recommendations.sort(key=lambda r: r.personalized_score, reverse=True)
    return recommendations[:limit]
