"""Unit + endpoint tests for the Phase 5 recommendation engine
(app.recommendations, app/routers/me.py's weights endpoints, and
app/routers/recommendations.py)."""
import uuid

import pytest

from app.models import REQUIRED_RATING_FIELDS, Pizzeria, Rating, Slice, User
from app.recommendations import (
    Neighbor,
    can_use_collaborative_filtering,
    get_recommendations,
    get_user_weights,
    pearson_similarity,
    qualifying_neighbors,
    weighted_attribute_score,
)

_RATING_PAYLOAD = {field: 7 for field in REQUIRED_RATING_FIELDS}


def _make_user(db, suffix=None):
    suffix = suffix or uuid.uuid4().hex[:8]
    user = User(
        auth0_sub=f"auth0|{suffix}",
        username=f"user_{suffix}",
        email=f"{suffix}@example.com",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _make_pizzeria(db, user, name="Joe's"):
    pizzeria = Pizzeria(name=name, created_by=user.id)
    db.add(pizzeria)
    db.commit()
    db.refresh(pizzeria)
    return pizzeria


def _make_slice(db, pizzeria, user, style_name="Plain"):
    slice_ = Slice(pizzeria_id=pizzeria.id, style_name=style_name, created_by=user.id)
    db.add(slice_)
    db.commit()
    db.refresh(slice_)
    return slice_


def _rate(db, slice_, user, **overrides):
    kwargs = {field: 5 for field in REQUIRED_RATING_FIELDS}
    kwargs.update(overrides)
    rating = Rating(slice_id=slice_.id, user_id=user.id, **kwargs)
    db.add(rating)
    db.commit()
    return rating


# ---------------------------------------------------------------------------
# weighted_attribute_score
# ---------------------------------------------------------------------------
def test_weighted_attribute_score_weighs_high_importance_attributes_more():
    weights = {"crust_flavor": 10, "value": 0}
    averages = {"crust_flavor": 9.0, "value": 1.0}
    # value's weight is 0, so it's excluded entirely: pure crust_flavor avg.
    assert weighted_attribute_score(weights, averages) == 9.0


def test_weighted_attribute_score_falls_back_to_unweighted_when_all_zero():
    weights = {"crust_flavor": 0, "value": 0}
    averages = {"crust_flavor": 8.0, "value": 2.0}
    assert weighted_attribute_score(weights, averages) == 5.0


def test_weighted_attribute_score_none_when_no_data():
    assert weighted_attribute_score({"crust_flavor": 5}, {}) is None


def test_weighted_attribute_score_renormalizes_over_present_attributes():
    # freshness has no data at all (e.g. never populated for this
    # pizzeria) -- it should be skipped, not treated as 0.
    weights = {"crust_flavor": 2, "value": 2, "freshness": 10}
    averages = {"crust_flavor": 10.0, "value": 0.0}
    assert weighted_attribute_score(weights, averages) == 5.0


# ---------------------------------------------------------------------------
# pearson_similarity
# ---------------------------------------------------------------------------
def test_pearson_similarity_perfectly_correlated_users():
    a = {"s1": 2.0, "s2": 4.0, "s3": 6.0}
    b = {"s1": 3.0, "s2": 6.0, "s3": 9.0}  # exactly 1.5x a, same shape
    similarity, n_shared = pearson_similarity(a, b)
    assert n_shared == 3
    assert similarity == pytest.approx(1.0)


def test_pearson_similarity_anti_correlated_users():
    a = {"s1": 1.0, "s2": 5.0, "s3": 9.0}
    b = {"s1": 9.0, "s2": 5.0, "s3": 1.0}
    similarity, _ = pearson_similarity(a, b)
    assert similarity == pytest.approx(-1.0)


def test_pearson_similarity_requires_at_least_two_shared_slices():
    a = {"s1": 5.0}
    b = {"s1": 5.0}
    similarity, n_shared = pearson_similarity(a, b)
    assert n_shared == 1
    assert similarity == 0.0


def test_pearson_similarity_zero_variance_is_undefined_not_a_crash():
    a = {"s1": 5.0, "s2": 5.0}
    b = {"s1": 1.0, "s2": 9.0}
    similarity, n_shared = pearson_similarity(a, b)
    assert n_shared == 2
    assert similarity == 0.0


# ---------------------------------------------------------------------------
# Cold start gating
# ---------------------------------------------------------------------------
def test_cold_start_blocks_collaborative_filtering_with_too_few_own_ratings(
    db_session,
):
    user = _make_user(db_session)
    neighbors = [Neighbor(user_id=uuid.uuid4(), similarity=0.9, n_shared=5)] * 3
    assert can_use_collaborative_filtering(db_session, user.id, neighbors) is False


def test_cold_start_blocks_collaborative_filtering_with_too_few_neighbors(
    db_session,
):
    user = _make_user(db_session)
    pizzeria = _make_pizzeria(db_session, user)
    slice_ = _make_slice(db_session, pizzeria, user)
    for _ in range(5):
        _rate(db_session, slice_, user)

    # Only one qualifying neighbor -- below cf_min_neighbors (2).
    neighbors = [Neighbor(user_id=uuid.uuid4(), similarity=0.9, n_shared=5)]
    assert can_use_collaborative_filtering(db_session, user.id, neighbors) is False


def test_qualifying_neighbors_filters_by_similarity_and_shared_count():
    neighbors = [
        Neighbor(user_id=uuid.uuid4(), similarity=0.9, n_shared=5),  # qualifies
        Neighbor(user_id=uuid.uuid4(), similarity=0.1, n_shared=5),  # too low sim
        Neighbor(user_id=uuid.uuid4(), similarity=0.9, n_shared=1),  # too few shared
    ]
    qualifying = qualifying_neighbors(neighbors)
    assert len(qualifying) == 1
    assert qualifying[0].similarity == 0.9
    assert qualifying[0].n_shared == 5


# ---------------------------------------------------------------------------
# get_user_weights defaults
# ---------------------------------------------------------------------------
def test_get_user_weights_defaults_to_neutral_five(db_session):
    user = _make_user(db_session)
    weights = get_user_weights(db_session, user.id)
    assert all(value == 5 for value in weights.values())


# ---------------------------------------------------------------------------
# get_recommendations: integration across the whole pipeline
# ---------------------------------------------------------------------------
def test_get_recommendations_cold_start_uses_weighted_fallback(db_session):
    user = _make_user(db_session, "me")
    other = _make_user(db_session, "other")
    pizzeria = _make_pizzeria(db_session, other, "New Pizzeria")
    slice_ = _make_slice(db_session, pizzeria, other)
    _rate(db_session, slice_, other, crust_flavor=9)

    recs = get_recommendations(db_session, user.id)
    assert len(recs) == 1
    assert recs[0].pizzeria.id == pizzeria.id
    assert recs[0].method == "weighted_fallback"
    assert recs[0].collaborative_score is None


def test_get_recommendations_excludes_already_rated_pizzerias(db_session):
    user = _make_user(db_session, "me2")
    other = _make_user(db_session, "other2")
    rated_pizzeria = _make_pizzeria(db_session, other, "Already Rated")
    rated_slice = _make_slice(db_session, rated_pizzeria, other)
    _rate(db_session, rated_slice, user)  # the user already rated this one

    new_pizzeria = _make_pizzeria(db_session, other, "Not Yet Rated")
    new_slice = _make_slice(db_session, new_pizzeria, other)
    _rate(db_session, new_slice, other)

    recs = get_recommendations(db_session, user.id)
    ids = {r.pizzeria.id for r in recs}
    assert rated_pizzeria.id not in ids
    assert new_pizzeria.id in ids


def test_get_recommendations_uses_collaborative_filtering_when_data_sufficient(
    db_session,
):
    user = _make_user(db_session, "fan")
    twin = _make_user(db_session, "twin")
    twin2 = _make_user(db_session, "twin2")

    pizzeria_a = _make_pizzeria(db_session, twin, "Shared Pizzeria")
    recommended_pizzeria = _make_pizzeria(db_session, twin, "Twin's Favorite")
    recommended_slice = _make_slice(db_session, recommended_pizzeria, twin)
    # Both twins love the not-yet-rated pizzeria.
    _rate(db_session, recommended_slice, twin, crust_flavor=10, value=10)
    _rate(db_session, recommended_slice, twin2, crust_flavor=10, value=10)

    # Build >= 2 shared slices with matching scores so the user and each
    # twin are highly (Pearson) correlated (cf_min_neighbors=2 qualifying
    # neighbors), and >= cf_min_user_ratings (5) own ratings for the user.
    for i in range(5):
        style = f"Style {i}"
        shared_slice_user = _make_slice(db_session, pizzeria_a, user, style)
        score = 3 + i  # varied so there's variance to correlate on
        _rate(
            db_session,
            shared_slice_user,
            user,
            crust_flavor=score,
            value=score,
        )
        _rate(
            db_session,
            shared_slice_user,
            twin,
            crust_flavor=score,
            value=score,
        )
        _rate(
            db_session,
            shared_slice_user,
            twin2,
            crust_flavor=score,
            value=score,
        )

    recs = get_recommendations(db_session, user.id)
    rec_ids = {r.pizzeria.id: r for r in recs}
    assert recommended_pizzeria.id in rec_ids
    assert rec_ids[recommended_pizzeria.id].method == "collaborative"
    assert rec_ids[recommended_pizzeria.id].collaborative_score is not None


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
def test_weights_endpoints_default_then_update(client, claims_as):
    claims_as("auth0|weights_user", "weights_user@example.com", "weights_user")

    resp = client.get("/me/weights")
    assert resp.status_code == 200
    body = resp.json()
    assert all(value == 5 for value in body.values())

    update_payload = {**body, "crust_flavor": 10, "value": 0}
    resp = client.put("/me/weights", json=update_payload)
    assert resp.status_code == 200
    assert resp.json()["crust_flavor"] == 10
    assert resp.json()["value"] == 0

    # Persisted: a second GET reflects the update.
    resp = client.get("/me/weights")
    assert resp.json()["crust_flavor"] == 10


def test_weights_endpoint_rejects_out_of_range_value(client, claims_as):
    claims_as("auth0|weights_user2", "weights_user2@example.com", "weights_user2")
    body = client.get("/me/weights").json()
    body["crust_flavor"] = 11
    resp = client.put("/me/weights", json=body)
    assert resp.status_code == 422


def test_recommendations_endpoint_returns_cold_start_fallback(client, claims_as):
    claims_as("auth0|rec_viewer", "rec_viewer@example.com", "rec_viewer")
    pizzeria_id = client.post("/pizzerias", json={"name": "Rec Pizzeria"}).json()["id"]
    slice_id = client.post(
        f"/pizzerias/{pizzeria_id}/slices", json={"style_name": "Plain"}
    ).json()["id"]

    # A different user rates it so there's data to recommend from.
    claims_as("auth0|other_rater", "other_rater@example.com", "other_rater")
    client.post(f"/slices/{slice_id}/ratings", json=_RATING_PAYLOAD)

    claims_as("auth0|rec_viewer", "rec_viewer@example.com", "rec_viewer")
    resp = client.get("/recommendations")
    assert resp.status_code == 200
    body = resp.json()
    assert body["method_summary"] == "weighted_fallback"
    assert any(item["id"] == pizzeria_id for item in body["items"])
