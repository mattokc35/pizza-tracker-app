"""API endpoint test for the pizzerias router."""


def test_create_and_list_pizzerias(client):
    create_resp = client.post(
        "/pizzerias",
        json={"name": "Lucali", "address": "575 Henry St, Brooklyn, NY"},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["name"] == "Lucali"
    # An address was supplied, so it gets geocoded (stub geocoder in
    # AUTH_STUB_MODE/no API key) rather than left null.
    assert created["lat"] is not None
    assert created["lng"] is not None

    list_resp = client.get("/pizzerias")
    assert list_resp.status_code == 200
    body = list_resp.json()
    assert body["total"] == 1
    assert body["items"][0]["name"] == "Lucali"


def test_create_pizzeria_without_address_stays_ungeocoded(client):
    create_resp = client.post("/pizzerias", json={"name": "No Address Pizza"})
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["lat"] is None
    assert created["lng"] is None


def test_create_pizzeria_with_explicit_coords_skips_geocoding(client):
    create_resp = client.post(
        "/pizzerias",
        json={
            "name": "Explicit Coords Pizza",
            "address": "123 Somewhere St",
            "lat": 10.0,
            "lng": 20.0,
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["lat"] == 10.0
    assert created["lng"] == 20.0


def test_get_pizzeria_detail_includes_computed_average_rating(client):
    pizzeria_id = client.post("/pizzerias", json={"name": "Di Fara"}).json()["id"]
    slice_id = client.post(
        f"/pizzerias/{pizzeria_id}/slices", json={"style_name": "Classic"}
    ).json()["id"]

    rating_payload = {
        "crust_flavor": 5,
        "crust_texture": 5,
        "crust_consistency": 5,
        "char_bake_level": 5,
        "chew_crispiness_balance": 5,
        "sauce_flavor": 5,
        "sauce_viscosity": 5,
        "sauce_sweetness_acidity": 5,
        "sauce_amount": 5,
        "cheese_quality": 5,
        "cheese_distribution": 5,
        "cheese_grease_level": 5,
        "cheese_browning": 5,
        "value": 5,
        "ingredient_quality": 5,
        "freshness": 5,
        "slice_size": 5,
        "serving_temperature": 5,
        "crust_topping_ratio": 5,
    }
    rating_resp = client.post(f"/slices/{slice_id}/ratings", json=rating_payload)
    assert rating_resp.status_code == 201

    detail_resp = client.get(f"/pizzerias/{pizzeria_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["average_rating"] == 5.0
    assert len(detail["slices"]) == 1
    assert detail["slices"][0]["average_rating"] == 5.0


def test_list_pizzerias_includes_average_rating(client):
    rated_id = client.post("/pizzerias", json={"name": "Di Fara"}).json()["id"]
    unrated_id = client.post("/pizzerias", json={"name": "Unrated Pizza"}).json()["id"]
    slice_id = client.post(
        f"/pizzerias/{rated_id}/slices", json={"style_name": "Classic"}
    ).json()["id"]
    rating_payload = {
        "crust_flavor": 4,
        "crust_texture": 4,
        "crust_consistency": 4,
        "char_bake_level": 4,
        "chew_crispiness_balance": 4,
        "sauce_flavor": 4,
        "sauce_viscosity": 4,
        "sauce_sweetness_acidity": 4,
        "sauce_amount": 4,
        "cheese_quality": 4,
        "cheese_distribution": 4,
        "cheese_grease_level": 4,
        "cheese_browning": 4,
        "value": 4,
        "ingredient_quality": 4,
        "freshness": 4,
        "slice_size": 4,
        "serving_temperature": 4,
        "crust_topping_ratio": 4,
    }
    rating_resp = client.post(f"/slices/{slice_id}/ratings", json=rating_payload)
    assert rating_resp.status_code == 201

    resp = client.get("/pizzerias")
    assert resp.status_code == 200
    items_by_id = {item["id"]: item for item in resp.json()["items"]}
    assert items_by_id[rated_id]["average_rating"] == 4.0
    assert items_by_id[unrated_id]["average_rating"] is None


def test_get_me_returns_stub_user(client):
    resp = client.get("/me")
    assert resp.status_code == 200
    body = resp.json()
    assert body["username"] == "stub_user"
