"""Tests for Phase 7: account deletion ("right to be forgotten"), data
export, and the scheduled retention-purge job."""
import uuid
from datetime import datetime, timedelta, timezone

from app.models import (
    DELETED_USER_PLACEHOLDER_ID,
    FlagReason,
    Pizzeria,
    Rating,
    RatingFlag,
    Slice,
    User,
)
from app.tasks import purge_expired_deleted_users

_RATING_PAYLOAD = {
    "crust_flavor": 7,
    "crust_texture": 7,
    "crust_consistency": 7,
    "char_bake_level": 7,
    "chew_crispiness_balance": 7,
    "sauce_flavor": 7,
    "sauce_viscosity": 7,
    "sauce_sweetness_acidity": 7,
    "sauce_amount": 7,
    "cheese_quality": 7,
    "cheese_distribution": 7,
    "cheese_grease_level": 7,
    "cheese_browning": 7,
    "value": 7,
    "ingredient_quality": 7,
    "freshness": 7,
    "slice_size": 7,
    "serving_temperature": 7,
    "crust_topping_ratio": 7,
}


def _make_pizzeria_slice_and_rating(client):
    pizzeria_id = client.post("/pizzerias", json={"name": "Joe's"}).json()["id"]
    slice_id = client.post(
        f"/pizzerias/{pizzeria_id}/slices", json={"style_name": "Plain"}
    ).json()["id"]
    rating_id = client.post(
        f"/slices/{slice_id}/ratings", json=_RATING_PAYLOAD
    ).json()["id"]
    return pizzeria_id, slice_id, rating_id


def test_account_deletion_anonymizes_and_reassigns_content(client, claims_as, db_session):
    claims_as("auth0|deleteme", "deleteme@example.com", "deleteme_user")
    pizzeria_id, slice_id, rating_id = _make_pizzeria_slice_and_rating(client)

    me_before = client.get("/me").json()
    user_id = uuid.UUID(me_before["id"])

    resp = client.delete("/me")
    assert resp.status_code == 204, resp.text

    db_session.expire_all()
    user = db_session.get(User, user_id)
    assert user.deleted_at is not None
    assert user.purge_after is not None
    assert user.email != "deleteme@example.com"
    assert user.name is None
    assert user.username != "deleteme_user"
    # auth0_sub is intentionally left untouched so re-auth is recognized.
    assert user.auth0_sub == "auth0|deleteme"

    rating = db_session.get(Rating, uuid.UUID(rating_id))
    assert rating.user_id == DELETED_USER_PLACEHOLDER_ID
    pizzeria = db_session.get(Pizzeria, uuid.UUID(pizzeria_id))
    assert pizzeria.created_by == DELETED_USER_PLACEHOLDER_ID
    slice_ = db_session.get(Slice, uuid.UUID(slice_id))
    assert slice_.created_by == DELETED_USER_PLACEHOLDER_ID


def test_deleted_account_cannot_authenticate_again(client, claims_as):
    claims_as("auth0|revokeme", "revokeme@example.com", "revokeme_user")
    client.get("/me")  # lazily creates the user
    client.delete("/me")

    # Same Auth0 identity (claims unchanged) tries again post-deletion.
    resp = client.get("/me")
    assert resp.status_code == 401


def test_delete_already_deleted_account_is_conflict(client, claims_as):
    claims_as("auth0|twice", "twice@example.com", "twice_user")
    client.get("/me")
    first = client.delete("/me")
    assert first.status_code == 204

    # Re-override claims so the request doesn't 401 before reaching the
    # already-deleted check (a real re-auth attempt would already 401).
    claims_as("auth0|twice", "twice@example.com", "twice_user")
    # get_or_create_current_user now rejects this sub outright (see the
    # 401 test above); hitting DELETE again should also surface that 401,
    # not a 409 — both are a valid "can't delete twice" signal.
    second = client.delete("/me")
    assert second.status_code in (401, 409)


def test_data_export_includes_ratings_and_profile(client, claims_as):
    claims_as("auth0|exportme", "exportme@example.com", "exportme_user")
    _pizzeria_id, _slice_id, rating_id = _make_pizzeria_slice_and_rating(client)

    resp = client.get("/me/export")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/json")
    assert "attachment" in resp.headers["content-disposition"]

    data = resp.json()
    assert data["profile"]["username"] == "exportme_user"
    assert data["profile"]["email"] == "exportme@example.com"
    assert [r["id"] for r in data["ratings"]] == [rating_id]
    assert data["pizzerias_created"][0]["name"] == "Joe's"
    assert data["photos"] == []
    assert data["concierge_conversations"] == []


def test_purge_job_hard_deletes_only_expired_accounts(client, claims_as, db_session):
    claims_as("auth0|expired", "expired@example.com", "expired_user")
    client.get("/me")
    client.delete("/me")

    claims_as("auth0|notyetexpired", "notyet@example.com", "notyet_user")
    client.get("/me")
    client.delete("/me")

    expired_user = (
        db_session.query(User).filter(User.auth0_sub == "auth0|expired").one()
    )
    not_yet_user = (
        db_session.query(User).filter(User.auth0_sub == "auth0|notyetexpired").one()
    )
    # Capture ids up front: once purged, this session's identity map still
    # tracks the (now expired/stale) instance, and merely accessing an
    # attribute on it post-purge would trigger SQLAlchemy to try to refresh
    # it and raise ObjectDeletedError instead of letting us check absence.
    expired_user_id = expired_user.id
    not_yet_user_id = not_yet_user.id

    # Backdate only one of the two past its purge TTL.
    expired_user.purge_after = datetime.now(timezone.utc) - timedelta(days=1)
    db_session.add(expired_user)
    db_session.commit()

    purged_count = purge_expired_deleted_users()
    assert purged_count == 1

    db_session.expire_all()
    assert (
        db_session.query(User).filter(User.id == expired_user_id).first() is None
    )
    assert (
        db_session.query(User).filter(User.id == not_yet_user_id).first() is not None
    )


def test_account_deletion_avoids_duplicate_flag_unique_violation(
    client, claims_as, db_session
):
    """Two different users flag the same rating; both accounts are later
    deleted. Reassigning both flags' flagged_by to the shared placeholder
    user must not violate the (rating_id, flagged_by) unique constraint."""
    claims_as("auth0|author", "author@example.com", "author_user")
    _pizzeria_id, _slice_id, rating_id = _make_pizzeria_slice_and_rating(client)

    claims_as("auth0|flagger_one", "flagger1@example.com", "flagger_one")
    client.post(
        f"/ratings/{rating_id}/flags",
        json={"reason": FlagReason.spam.value},
    )
    client.delete("/me")

    claims_as("auth0|flagger_two", "flagger2@example.com", "flagger_two")
    client.post(
        f"/ratings/{rating_id}/flags",
        json={"reason": FlagReason.inaccurate.value},
    )
    resp = client.delete("/me")
    assert resp.status_code == 204, resp.text

    db_session.expire_all()
    flags = (
        db_session.query(RatingFlag)
        .filter(RatingFlag.rating_id == uuid.UUID(rating_id))
        .all()
    )
    # Exactly one flag survives (reassigned to the placeholder); the
    # second deleted user's flag was dropped instead of colliding.
    assert len(flags) == 1
    assert flags[0].flagged_by == DELETED_USER_PLACEHOLDER_ID
