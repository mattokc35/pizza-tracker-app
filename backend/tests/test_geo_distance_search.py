"""Tests for the geo-distance ("near me") search on GET /pizzerias.

These run against the SQLite in-memory test DB, so they exercise the
pure-Python haversine fallback path in app.crud.list_pizzerias_near rather
than the real PostGIS ST_DWithin/ST_Distance queries used against Postgres
in production -- see app/crud.py for why the two paths share the same
sorting/filtering semantics.
"""


def _create_pizzeria(client, name, lat, lng):
    resp = client.post(
        "/pizzerias",
        json={"name": name, "address": f"{name} address", "lat": lat, "lng": lng},
    )
    assert resp.status_code == 201
    return resp.json()


# Times Square, NYC as the search origin.
ORIGIN_LAT, ORIGIN_LNG = 40.7580, -73.9855


def test_near_me_search_sorts_by_distance_ascending(client):
    _create_pizzeria(client, "Far Pizza", 40.9, -73.9855)  # ~9.7 miles north
    _create_pizzeria(client, "Near Pizza", 40.76, -73.9855)  # ~0.14 miles
    _create_pizzeria(client, "Mid Pizza", 40.80, -73.9855)  # ~2.9 miles

    resp = client.get(
        "/pizzerias",
        params={"lat": ORIGIN_LAT, "lng": ORIGIN_LNG, "radius_miles": 20},
    )
    assert resp.status_code == 200
    body = resp.json()
    names = [item["name"] for item in body["items"]]
    assert names == ["Near Pizza", "Mid Pizza", "Far Pizza"]

    distances = [item["distance_miles"] for item in body["items"]]
    assert distances == sorted(distances)
    assert all(d is not None for d in distances)


def test_near_me_search_filters_by_radius(client):
    _create_pizzeria(client, "Within Radius", 40.76, -73.9855)  # ~0.14 miles
    _create_pizzeria(client, "Outside Radius", 41.5, -73.9855)  # ~51 miles

    resp = client.get(
        "/pizzerias",
        params={"lat": ORIGIN_LAT, "lng": ORIGIN_LNG, "radius_miles": 5},
    )
    assert resp.status_code == 200
    body = resp.json()
    names = [item["name"] for item in body["items"]]
    assert names == ["Within Radius"]
    assert body["total"] == 1


def test_near_me_search_excludes_pizzerias_without_coordinates(client):
    client.post("/pizzerias", json={"name": "No Coords Pizza"})
    _create_pizzeria(client, "Has Coords Pizza", 40.76, -73.9855)

    resp = client.get(
        "/pizzerias",
        params={"lat": ORIGIN_LAT, "lng": ORIGIN_LNG, "radius_miles": 20},
    )
    assert resp.status_code == 200
    names = [item["name"] for item in resp.json()["items"]]
    assert names == ["Has Coords Pizza"]


def test_plain_list_without_lat_lng_unaffected(client):
    _create_pizzeria(client, "Some Pizza", 40.76, -73.9855)

    resp = client.get("/pizzerias")
    assert resp.status_code == 200
    body = resp.json()
    assert body["items"][0]["distance_miles"] is None
