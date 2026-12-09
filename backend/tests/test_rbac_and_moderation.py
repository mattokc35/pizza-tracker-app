"""Tests for Phase 3: RBAC, public profiles, flagging, and moderation."""
import uuid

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


def _make_pizzeria_and_slice(client):
    pizzeria_id = client.post("/pizzerias", json={"name": "Joe's"}).json()["id"]
    slice_id = client.post(
        f"/pizzerias/{pizzeria_id}/slices", json={"style_name": "Plain"}
    ).json()["id"]
    return pizzeria_id, slice_id


# ---------------------------------------------------------------------------
# RBAC
# ---------------------------------------------------------------------------
def test_regular_user_cannot_edit_or_delete_pizzeria(client, claims_as):
    claims_as("auth0|regular", "regular@example.com", "regular_user")
    pizzeria_id, _ = _make_pizzeria_and_slice(client)

    resp = client.patch(f"/pizzerias/{pizzeria_id}", json={"name": "New Name"})
    assert resp.status_code == 403

    resp = client.delete(f"/pizzerias/{pizzeria_id}")
    assert resp.status_code == 403


def test_db_role_grants_moderator_access_without_auth0_claim(client, claims_as):
    # No role claim present (hybrid fallback): DB role must be consulted.
    claims_as("auth0|mod", "mod@example.com", "mod_user")
    pizzeria_id, _ = _make_pizzeria_and_slice(client)
    mod_user_id = client.get("/me").json()["id"]

    # Promote via the admin-only endpoint, acting as a separate claim-based
    # admin identity (simulating an existing admin's action).
    claims_as(
        "auth0|bootstrap-admin", "admin@example.com", "bootstrap_admin", role="admin"
    )
    resp = client.patch(f"/users/{mod_user_id}/role", json={"role": "moderator"})
    assert resp.status_code == 200

    # Switch back to the (now DB-promoted, no claim) moderator and confirm
    # access is granted purely from the DB role.
    claims_as("auth0|mod", "mod@example.com", "mod_user")
    resp = client.patch(f"/pizzerias/{pizzeria_id}", json={"name": "Renamed"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Renamed"


def test_auth0_role_claim_takes_precedence_over_db_role(client, claims_as):
    # DB role stays "user" but the Auth0 claim says moderator: the claim
    # should win (hybrid RBAC).
    claims_as("auth0|claimmod", "claimmod@example.com", "claim_mod", role="moderator")
    pizzeria_id, _ = _make_pizzeria_and_slice(client)

    resp = client.patch(f"/pizzerias/{pizzeria_id}", json={"name": "Claimed"})
    assert resp.status_code == 200


def test_moderator_can_edit_and_delete_slice(client, claims_as):
    claims_as("auth0|mod2", "mod2@example.com", "mod2_user", role="moderator")
    pizzeria_id, slice_id = _make_pizzeria_and_slice(client)

    resp = client.patch(
        f"/pizzerias/{pizzeria_id}/slices/{slice_id}", json={"style_name": "Sicilian"}
    )
    assert resp.status_code == 200
    assert resp.json()["style_name"] == "Sicilian"

    resp = client.delete(f"/pizzerias/{pizzeria_id}/slices/{slice_id}")
    assert resp.status_code == 204


def test_admin_role_update_requires_admin(client, claims_as):
    claims_as("auth0|regular2", "regular2@example.com", "regular2_user")
    me = client.get("/me").json()

    resp = client.patch(f"/users/{me['id']}/role", json={"role": "admin"})
    assert resp.status_code == 403

    claims_as("auth0|admin2", "admin2@example.com", "admin2_user", role="admin")
    resp = client.patch(f"/users/{me['id']}/role", json={"role": "moderator"})
    assert resp.status_code == 200
    assert resp.json()["role"] == "moderator"


# ---------------------------------------------------------------------------
# Public profile
# ---------------------------------------------------------------------------
def test_public_profile_stats_and_badges(client, claims_as):
    claims_as("auth0|reviewer", "reviewer@example.com", "reviewer_one")
    pizzeria_id, slice_id = _make_pizzeria_and_slice(client)
    resp = client.post(f"/slices/{slice_id}/ratings", json=_RATING_PAYLOAD)
    assert resp.status_code == 201

    profile = client.get("/users/reviewer_one")
    assert profile.status_code == 200
    body = profile.json()
    assert body["username"] == "reviewer_one"
    assert body["rating_count"] == 1
    assert body["pizzerias_rated_count"] == 1
    # Single reviewer with 1 rating ranks #1 by count -> Top Reviewer badge.
    assert "Top Reviewer" in body["badges"]
    assert "email" not in body
    assert "auth0_sub" not in body


def test_public_profile_404_for_unknown_username(client):
    resp = client.get("/users/does-not-exist")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Flagging + moderation queue
# ---------------------------------------------------------------------------
def test_flag_rating_and_duplicate_flag_conflicts(client, claims_as):
    claims_as("auth0|author", "author@example.com", "author_user")
    _, slice_id = _make_pizzeria_and_slice(client)
    rating_id = client.post(f"/slices/{slice_id}/ratings", json=_RATING_PAYLOAD).json()[
        "id"
    ]

    claims_as("auth0|flagger", "flagger@example.com", "flagger_user")
    resp = client.post(f"/ratings/{rating_id}/flags", json={"reason": "spam"})
    assert resp.status_code == 201
    assert resp.json()["status"] == "pending"

    # Same user flagging the same rating again -> 409.
    resp = client.post(f"/ratings/{rating_id}/flags", json={"reason": "other"})
    assert resp.status_code == 409


def test_flag_unknown_rating_404(client, claims_as):
    claims_as("auth0|flagger2", "flagger2@example.com", "flagger2_user")
    resp = client.post(f"/ratings/{uuid.uuid4()}/flags", json={"reason": "spam"})
    assert resp.status_code == 404


def test_moderation_queue_requires_moderator_role(client, claims_as):
    claims_as("auth0|plain", "plain@example.com", "plain_user")
    resp = client.get("/moderation/flags")
    assert resp.status_code == 403


def test_moderation_queue_lists_pending_flags_and_dismiss_resolves(
    client, claims_as
):
    claims_as("auth0|author2", "author2@example.com", "author2_user")
    _, slice_id = _make_pizzeria_and_slice(client)
    rating_id = client.post(f"/slices/{slice_id}/ratings", json=_RATING_PAYLOAD).json()[
        "id"
    ]

    claims_as("auth0|flagger3", "flagger3@example.com", "flagger3_user")
    flag_id = client.post(
        f"/ratings/{rating_id}/flags", json={"reason": "inaccurate"}
    ).json()["id"]

    claims_as("auth0|mod3", "mod3@example.com", "mod3_user", role="moderator")
    queue = client.get("/moderation/flags?status=pending")
    assert queue.status_code == 200
    body = queue.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == flag_id
    assert body["items"][0]["rating"]["id"] == rating_id

    resolve = client.post(
        f"/moderation/flags/{flag_id}/resolve", json={"action": "dismiss"}
    )
    assert resolve.status_code == 200
    assert resolve.json()["action"] == "dismiss_flag"

    # Resolving twice -> 409 (already resolved).
    resolve_again = client.post(
        f"/moderation/flags/{flag_id}/resolve", json={"action": "dismiss"}
    )
    assert resolve_again.status_code == 409

    # No longer in the pending queue.
    queue_after = client.get("/moderation/flags?status=pending")
    assert queue_after.json()["total"] == 0


def test_moderation_resolve_delete_rating_removes_rating(client, claims_as):
    claims_as("auth0|author3", "author3@example.com", "author3_user")
    _, slice_id = _make_pizzeria_and_slice(client)
    rating_id = client.post(f"/slices/{slice_id}/ratings", json=_RATING_PAYLOAD).json()[
        "id"
    ]

    claims_as("auth0|flagger4", "flagger4@example.com", "flagger4_user")
    flag_id = client.post(
        f"/ratings/{rating_id}/flags", json={"reason": "inappropriate"}
    ).json()["id"]

    claims_as("auth0|mod4", "mod4@example.com", "mod4_user", role="moderator")
    resolve = client.post(
        f"/moderation/flags/{flag_id}/resolve", json={"action": "delete_rating"}
    )
    assert resolve.status_code == 200
    assert resolve.json()["action"] == "delete_rating"

    detail = client.get(f"/slices/{slice_id}/ratings")
    assert detail.json()["items"] == []


def test_direct_rating_delete_requires_moderator(client, claims_as):
    claims_as("auth0|author4", "author4@example.com", "author4_user")
    _, slice_id = _make_pizzeria_and_slice(client)
    rating_id = client.post(f"/slices/{slice_id}/ratings", json=_RATING_PAYLOAD).json()[
        "id"
    ]

    resp = client.delete(f"/ratings/{rating_id}")
    assert resp.status_code == 403

    claims_as("auth0|mod5", "mod5@example.com", "mod5_user", role="moderator")
    resp = client.delete(f"/ratings/{rating_id}")
    assert resp.status_code == 204


# ---------------------------------------------------------------------------
# Profile sync / self-service name & username editing
# ---------------------------------------------------------------------------
def _claims_sub_only(client_app, sub: str):
    """Simulate an access token with no email/username claims (e.g. a Google
    OAuth login), as opposed to claims_as which always injects both."""
    from app.auth import get_current_claims

    client_app.dependency_overrides[get_current_claims] = lambda: {"sub": sub}


def test_new_user_from_sub_only_claims_gets_normalized_placeholder_username(client):
    _claims_sub_only(client.app, "google-oauth2|100161862587508431499")
    me = client.get("/me").json()
    # No raw "|" (the character that broke Next.js route decoding) and no
    # uppercase/odd characters leak into the generated placeholder.
    assert "|" not in me["username"]
    assert me["username"] == me["username"].lower()


def test_sync_profile_fills_in_name_and_username(client):
    _claims_sub_only(client.app, "google-oauth2|100161862587508431499")
    client.get("/me")  # lazily create the user first

    resp = client.post(
        "/me/sync-profile",
        json={"name": "Matt O", "nickname": "MattOKC", "email": "mattokc@example.com"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "Matt O"
    assert body["username"] == "mattokc"


def test_sync_profile_dedupes_username_collisions(client, claims_as):
    claims_as("auth0|existing", "existing@example.com", "mattokc")
    client.get("/me")  # create the existing "mattokc" user

    _claims_sub_only(client.app, "google-oauth2|200")
    client.get("/me")
    resp = client.post("/me/sync-profile", json={"nickname": "mattokc"})
    assert resp.status_code == 200
    assert resp.json()["username"] == "mattokc2"


def test_sync_profile_does_not_clobber_manually_edited_fields(client):
    _claims_sub_only(client.app, "google-oauth2|300")
    client.get("/me")
    client.patch("/me", json={"username": "custom_name", "name": "Custom Name"})

    resp = client.post(
        "/me/sync-profile",
        json={"name": "Auth0 Name", "nickname": "auth0nick"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["username"] == "custom_name"
    assert body["name"] == "Custom Name"


def test_update_my_profile_sets_edit_flags_and_persists(client, claims_as):
    claims_as("auth0|editor", "editor@example.com", "editor_user")
    resp = client.patch("/me", json={"name": "Editor Name"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Editor Name"

    me = client.get("/me").json()
    assert me["name"] == "Editor Name"


def test_update_my_profile_rejects_duplicate_username(client, claims_as):
    claims_as("auth0|taken", "taken@example.com", "taken_username")
    client.get("/me")  # create the "taken_username" user

    claims_as("auth0|wants_it", "wants_it@example.com", "wants_it_user")

    resp = client.patch("/me", json={"username": "taken_username"})
    assert resp.status_code == 409
