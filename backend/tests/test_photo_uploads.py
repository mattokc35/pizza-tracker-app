"""Tests for Phase 4: photo uploads, EXIF stripping, AI tagging, and the
photo moderation queue."""
import io
import uuid

from PIL import Image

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
    rating_id = client.post(f"/slices/{slice_id}/ratings", json=_RATING_PAYLOAD).json()[
        "id"
    ]
    return rating_id


def _make_pizzeria_slice_and_rating_ids(client):
    """Like ``_make_pizzeria_slice_and_rating`` but also returns the slice
    id, for tests that need to re-fetch the rating via the slice's ratings
    list (the only endpoint exposing ``RatingOut.photos``)."""
    pizzeria_id = client.post("/pizzerias", json={"name": "Joe's"}).json()["id"]
    slice_id = client.post(
        f"/pizzerias/{pizzeria_id}/slices", json={"style_name": "Plain"}
    ).json()["id"]
    rating_id = client.post(f"/slices/{slice_id}/ratings", json=_RATING_PAYLOAD).json()[
        "id"
    ]
    return slice_id, rating_id


def _jpeg_bytes_with_exif(size=(50, 30), color=(255, 0, 0)) -> bytes:
    """A tiny in-memory JPEG carrying a camera-model EXIF tag + GPS info,
    so tests can assert the processed copy has neither."""
    img = Image.new("RGB", size, color=color)
    exif = img.getexif()
    exif[0x0110] = "TestCameraModel"  # Model
    gps_ifd = {1: "N", 2: (40.0, 0.0, 0.0), 3: "W", 4: (74.0, 0.0, 0.0)}
    exif[0x8825] = gps_ifd  # GPSInfo IFD pointer
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


def _upload_photo(
    client, rating_id, *, data: bytes | None = None, content_type="image/jpeg"
):
    data = data if data is not None else _jpeg_bytes_with_exif()
    presign = client.post(
        f"/ratings/{rating_id}/photos/presign",
        json={"content_type": content_type, "size_bytes": len(data)},
    )
    assert presign.status_code == 201, presign.text
    body = presign.json()
    put_resp = client.put(
        body["upload_url"], content=data, headers=body["required_headers"]
    )
    assert put_resp.status_code == 204, put_resp.text
    complete = client.post(
        f"/ratings/{rating_id}/photos/{body['photo_id']}/complete"
    )
    assert complete.status_code == 202, complete.text
    return complete.json()


# ---------------------------------------------------------------------------
# Upload pipeline: presign -> upload -> complete -> processed
# ---------------------------------------------------------------------------
def test_photo_upload_pipeline_processes_strips_exif_and_tags(client, claims_as):
    claims_as("auth0|uploader", "uploader@example.com", "uploader_user")
    slice_id, rating_id = _make_pizzeria_slice_and_rating_ids(client)

    photo = _upload_photo(client, rating_id)
    # Eager Celery mode means processing has already completed by the time
    # the complete() call returns.
    assert photo["status"] == "ready"
    assert photo["moderation_status"] == "visible"
    assert photo["width"] == 50
    assert photo["height"] == 30
    assert photo["cdn_url"] is not None
    assert len(photo["tags"]) == 3

    # Fetch the processed bytes back and assert no EXIF/GPS metadata
    # survived stripping.
    img_resp = client.get(photo["cdn_url"])
    assert img_resp.status_code == 200
    reread = Image.open(io.BytesIO(img_resp.content))
    assert reread.getexif() == {}

    # The processed photo also shows up embedded on the rating via
    # GET /slices/{slice_id}/ratings (RatingOut.photos == visible_photos).
    rating_resp = client.get(f"/slices/{slice_id}/ratings")
    assert rating_resp.status_code == 200
    ratings_by_id = {r["id"]: r for r in rating_resp.json()["items"]}
    assert [p["id"] for p in ratings_by_id[rating_id]["photos"]] == [photo["id"]]


def test_ai_tagging_is_deterministic_for_identical_bytes(client, claims_as):
    claims_as("auth0|uploader2", "uploader2@example.com", "uploader2_user")
    rating_id = _make_pizzeria_slice_and_rating(client)
    data = _jpeg_bytes_with_exif(color=(10, 20, 30))

    photo1 = _upload_photo(client, rating_id, data=data)
    photo2 = _upload_photo(client, rating_id, data=data)

    labels1 = sorted(t["label"] for t in photo1["tags"])
    labels2 = sorted(t["label"] for t in photo2["tags"])
    assert labels1 == labels2


def test_presign_rejects_disallowed_content_type(client, claims_as):
    claims_as("auth0|uploader3", "uploader3@example.com", "uploader3_user")
    rating_id = _make_pizzeria_slice_and_rating(client)

    resp = client.post(
        f"/ratings/{rating_id}/photos/presign",
        json={"content_type": "image/gif", "size_bytes": 100},
    )
    assert resp.status_code == 422


def test_presign_rejects_oversized_file(client, claims_as):
    claims_as("auth0|uploader4", "uploader4@example.com", "uploader4_user")
    rating_id = _make_pizzeria_slice_and_rating(client)

    resp = client.post(
        f"/ratings/{rating_id}/photos/presign",
        json={"content_type": "image/jpeg", "size_bytes": 11 * 1024 * 1024},
    )
    assert resp.status_code == 422


def test_presign_enforces_max_photos_per_rating(client, claims_as):
    claims_as("auth0|uploader5", "uploader5@example.com", "uploader5_user")
    rating_id = _make_pizzeria_slice_and_rating(client)

    for _ in range(5):
        _upload_photo(client, rating_id)

    resp = client.post(
        f"/ratings/{rating_id}/photos/presign",
        json={"content_type": "image/jpeg", "size_bytes": 100},
    )
    assert resp.status_code == 422


def test_complete_requires_uploader_and_cannot_double_complete(client, claims_as):
    claims_as("auth0|uploader6", "uploader6@example.com", "uploader6_user")
    rating_id = _make_pizzeria_slice_and_rating(client)
    data = _jpeg_bytes_with_exif()
    presign = client.post(
        f"/ratings/{rating_id}/photos/presign",
        json={"content_type": "image/jpeg", "size_bytes": len(data)},
    ).json()
    client.put(presign["upload_url"], content=data, headers=presign["required_headers"])

    claims_as("auth0|other_user", "other_user@example.com", "other_user")
    forbidden = client.post(
        f"/ratings/{rating_id}/photos/{presign['photo_id']}/complete"
    )
    assert forbidden.status_code == 403

    claims_as("auth0|uploader6", "uploader6@example.com", "uploader6_user")
    ok = client.post(f"/ratings/{rating_id}/photos/{presign['photo_id']}/complete")
    assert ok.status_code == 202

    again = client.post(f"/ratings/{rating_id}/photos/{presign['photo_id']}/complete")
    assert again.status_code == 409


def test_invalid_image_bytes_are_rejected_by_processing(client, claims_as):
    claims_as("auth0|uploader7", "uploader7@example.com", "uploader7_user")
    rating_id = _make_pizzeria_slice_and_rating(client)
    garbage = b"this is not an image"

    photo = _upload_photo(client, rating_id, data=garbage)
    assert photo["status"] == "rejected"
    assert photo["cdn_url"] is None


# ---------------------------------------------------------------------------
# Delete: uploader or moderator only
# ---------------------------------------------------------------------------
def test_delete_photo_allowed_for_uploader_denied_for_others(client, claims_as):
    claims_as("auth0|owner_user", "owner_user@example.com", "owner_user")
    rating_id = _make_pizzeria_slice_and_rating(client)
    photo = _upload_photo(client, rating_id)

    claims_as("auth0|stranger", "stranger@example.com", "stranger")
    forbidden = client.delete(f"/ratings/{rating_id}/photos/{photo['id']}")
    assert forbidden.status_code == 403

    claims_as("auth0|owner_user", "owner_user@example.com", "owner_user")
    ok = client.delete(f"/ratings/{rating_id}/photos/{photo['id']}")
    assert ok.status_code == 204


def test_delete_photo_allowed_for_moderator(client, claims_as):
    claims_as("auth0|owner_user2", "owner_user2@example.com", "owner_user2")
    rating_id = _make_pizzeria_slice_and_rating(client)
    photo = _upload_photo(client, rating_id)

    claims_as(
        "auth0|mod_deleter", "mod_deleter@example.com", "mod_deleter", role="moderator"
    )
    resp = client.delete(f"/ratings/{rating_id}/photos/{photo['id']}")
    assert resp.status_code == 204


def test_delete_unknown_photo_404(client, claims_as):
    claims_as("auth0|u404", "u404@example.com", "u404")
    rating_id = _make_pizzeria_slice_and_rating(client)
    resp = client.delete(f"/ratings/{rating_id}/photos/{uuid.uuid4()}")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Photo flagging + moderation queue
# ---------------------------------------------------------------------------
def test_flag_photo_and_duplicate_flag_conflicts(client, claims_as):
    claims_as("auth0|photo_author", "photo_author@example.com", "photo_author")
    rating_id = _make_pizzeria_slice_and_rating(client)
    photo = _upload_photo(client, rating_id)

    claims_as("auth0|photo_flagger", "photo_flagger@example.com", "photo_flagger")
    resp = client.post(
        f"/photos/{photo['id']}/flags", json={"reason": "inappropriate"}
    )
    assert resp.status_code == 201
    assert resp.json()["status"] == "pending"

    dup = client.post(
        f"/photos/{photo['id']}/flags", json={"reason": "spam"}
    )
    assert dup.status_code == 409


def test_flag_unknown_photo_404(client, claims_as):
    claims_as("auth0|photo_flagger2", "photo_flagger2@example.com", "photo_flagger2")
    resp = client.post(f"/photos/{uuid.uuid4()}/flags", json={"reason": "spam"})
    assert resp.status_code == 404


def test_photo_moderation_queue_requires_moderator(client, claims_as):
    claims_as("auth0|plain_photo", "plain_photo@example.com", "plain_photo")
    resp = client.get("/moderation/photo-flags")
    assert resp.status_code == 403


def test_photo_moderation_queue_dismiss_resolves_flag(client, claims_as):
    claims_as("auth0|photo_author2", "photo_author2@example.com", "photo_author2")
    rating_id = _make_pizzeria_slice_and_rating(client)
    photo = _upload_photo(client, rating_id)

    claims_as("auth0|photo_flagger3", "photo_flagger3@example.com", "photo_flagger3")
    flag_id = client.post(
        f"/photos/{photo['id']}/flags", json={"reason": "other"}
    ).json()["id"]

    claims_as("auth0|photo_mod", "photo_mod@example.com", "photo_mod", role="moderator")
    queue = client.get("/moderation/photo-flags?status=pending")
    assert queue.status_code == 200
    body = queue.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == flag_id
    assert body["items"][0]["photo"]["id"] == photo["id"]

    resolve = client.post(
        f"/moderation/photo-flags/{flag_id}/resolve", json={"action": "dismiss"}
    )
    assert resolve.status_code == 200
    assert resolve.json()["action"] == "dismiss_photo_flag"

    resolve_again = client.post(
        f"/moderation/photo-flags/{flag_id}/resolve", json={"action": "dismiss"}
    )
    assert resolve_again.status_code == 409

    queue_after = client.get("/moderation/photo-flags?status=pending")
    assert queue_after.json()["total"] == 0


def test_photo_moderation_remove_photo_hides_it_from_rating(client, claims_as):
    claims_as("auth0|photo_author3", "photo_author3@example.com", "photo_author3")
    slice_id, rating_id = _make_pizzeria_slice_and_rating_ids(client)
    photo = _upload_photo(client, rating_id)

    claims_as("auth0|photo_flagger4", "photo_flagger4@example.com", "photo_flagger4")
    flag_id = client.post(
        f"/photos/{photo['id']}/flags", json={"reason": "inappropriate"}
    ).json()["id"]

    claims_as(
        "auth0|photo_mod2", "photo_mod2@example.com", "photo_mod2", role="moderator"
    )
    resolve = client.post(
        f"/moderation/photo-flags/{flag_id}/resolve", json={"action": "remove_photo"}
    )
    assert resolve.status_code == 200
    assert resolve.json()["action"] == "remove_photo"

    rating_resp = client.get(f"/slices/{slice_id}/ratings")
    ratings_by_id = {r["id"]: r for r in rating_resp.json()["items"]}
    assert ratings_by_id[rating_id]["photos"] == []
