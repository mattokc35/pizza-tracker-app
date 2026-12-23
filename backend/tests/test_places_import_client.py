"""Tests for the Phase 9 Places API (New) client (app.places_import.client).

Mocks httpx.post/httpx.get directly (same pattern as test_geocoding.py)
since no httpx-mocking library is in requirements.txt.
"""
import httpx
import pytest

from app.places_import.client import (
    NearbyPlace,
    PlaceDetails,
    PlacesApiError,
    PlacesClient,
)


def test_places_client_rejects_empty_api_key():
    with pytest.raises(ValueError):
        PlacesClient(api_key="")


def test_search_nearby_parses_results(monkeypatch):
    def fake_post(url, headers=None, json=None, timeout=None):
        assert url.endswith("/places:searchNearby")
        assert headers["X-Goog-Api-Key"] == "fake-key"
        assert "places.id" in headers["X-Goog-FieldMask"]
        assert json["locationRestriction"]["circle"]["radius"] == 700.0
        request = httpx.Request("POST", url)
        return httpx.Response(
            200,
            json={
                "places": [
                    {
                        "id": "place-1",
                        "displayName": {"text": "Joe's Pizza"},
                        "formattedAddress": "123 Pizza St, New York, NY",
                        "location": {"latitude": 40.73, "longitude": -73.99},
                        "primaryType": "pizza_restaurant",
                        "types": ["pizza_restaurant", "restaurant"],
                        "businessStatus": "OPERATIONAL",
                    }
                ]
            },
            request=request,
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    client = PlacesClient(api_key="fake-key")
    results = client.search_nearby(lat=40.73, lng=-73.99, radius_meters=700.0)
    assert results == [
        NearbyPlace(
            place_id="place-1",
            display_name="Joe's Pizza",
            formatted_address="123 Pizza St, New York, NY",
            lat=40.73,
            lng=-73.99,
            primary_type="pizza_restaurant",
            types=["pizza_restaurant", "restaurant"],
            business_status="OPERATIONAL",
        )
    ]


def test_search_nearby_handles_empty_results(monkeypatch):
    def fake_post(url, headers=None, json=None, timeout=None):
        request = httpx.Request("POST", url)
        return httpx.Response(200, json={}, request=request)

    monkeypatch.setattr(httpx, "post", fake_post)
    client = PlacesClient(api_key="fake-key")
    assert client.search_nearby(lat=40.73, lng=-73.99, radius_meters=700.0) == []


def test_search_nearby_raises_on_error_response(monkeypatch):
    def fake_post(url, headers=None, json=None, timeout=None):
        request = httpx.Request("POST", url)
        return httpx.Response(400, json={"error": "bad request"}, request=request)

    monkeypatch.setattr(httpx, "post", fake_post)
    client = PlacesClient(api_key="fake-key")
    with pytest.raises(PlacesApiError):
        client.search_nearby(lat=40.73, lng=-73.99, radius_meters=700.0)


def test_get_place_details_parses_photo_reference(monkeypatch):
    def fake_get(url, headers=None, params=None, timeout=None, follow_redirects=None):
        assert url.endswith("/places/place-1")
        assert headers["X-Goog-Api-Key"] == "fake-key"
        request = httpx.Request("GET", url)
        return httpx.Response(
            200,
            json={
                "id": "place-1",
                "displayName": {"text": "Joe's Pizza"},
                "formattedAddress": "123 Pizza St, New York, NY",
                "location": {"latitude": 40.73, "longitude": -73.99},
                "primaryType": "pizza_restaurant",
                "types": ["pizza_restaurant"],
                "businessStatus": "OPERATIONAL",
                "rating": 4.5,
                "userRatingCount": 1200,
                "photos": [{"name": "places/place-1/photos/photo-1"}],
            },
            request=request,
        )

    monkeypatch.setattr(httpx, "get", fake_get)
    client = PlacesClient(api_key="fake-key")
    details = client.get_place_details("place-1")
    assert details == PlaceDetails(
        place_id="place-1",
        display_name="Joe's Pizza",
        formatted_address="123 Pizza St, New York, NY",
        lat=40.73,
        lng=-73.99,
        primary_type="pizza_restaurant",
        types=["pizza_restaurant"],
        business_status="OPERATIONAL",
        rating=4.5,
        user_rating_count=1200,
        photo_reference="places/place-1/photos/photo-1",
    )


def test_get_place_details_handles_no_photos(monkeypatch):
    def fake_get(url, headers=None, params=None, timeout=None, follow_redirects=None):
        request = httpx.Request("GET", url)
        return httpx.Response(
            200,
            json={"id": "place-2", "displayName": {"text": "No Photo Pizza"}},
            request=request,
        )

    monkeypatch.setattr(httpx, "get", fake_get)
    client = PlacesClient(api_key="fake-key")
    details = client.get_place_details("place-2")
    assert details.photo_reference is None


def test_get_place_details_raises_on_error_response(monkeypatch):
    def fake_get(url, headers=None, params=None, timeout=None, follow_redirects=None):
        request = httpx.Request("GET", url)
        return httpx.Response(404, json={"error": "not found"}, request=request)

    monkeypatch.setattr(httpx, "get", fake_get)
    client = PlacesClient(api_key="fake-key")
    with pytest.raises(PlacesApiError):
        client.get_place_details("missing-place")


def test_fetch_photo_media_returns_bytes(monkeypatch):
    def fake_get(url, headers=None, params=None, timeout=None, follow_redirects=None):
        assert url.endswith("/places/place-1/photos/photo-1/media")
        assert params["key"] == "fake-key"
        request = httpx.Request("GET", url)
        return httpx.Response(200, content=b"fake-jpeg-bytes", request=request)

    monkeypatch.setattr(httpx, "get", fake_get)
    client = PlacesClient(api_key="fake-key")
    content = client.fetch_photo_media("places/place-1/photos/photo-1")
    assert content == b"fake-jpeg-bytes"


def test_fetch_photo_media_raises_on_error_response(monkeypatch):
    def fake_get(url, headers=None, params=None, timeout=None, follow_redirects=None):
        request = httpx.Request("GET", url)
        return httpx.Response(403, json={"error": "forbidden"}, request=request)

    monkeypatch.setattr(httpx, "get", fake_get)
    client = PlacesClient(api_key="fake-key")
    with pytest.raises(PlacesApiError):
        client.fetch_photo_media("places/place-1/photos/photo-1")
