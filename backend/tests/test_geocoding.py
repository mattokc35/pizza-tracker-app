"""Unit tests for the pluggable geocoding client (app.geocoding)."""
import httpx
import pytest

from app.geocoding import (
    FallbackGeocoder,
    GeocodeResult,
    GoogleGeocoder,
    StubGeocoder,
    haversine_distance_miles,
)


def test_stub_geocoder_is_deterministic():
    stub = StubGeocoder()
    result1 = stub.geocode("575 Henry St, Brooklyn, NY")
    result2 = stub.geocode("575 Henry St, Brooklyn, NY")
    assert result1 is not None
    assert result1.source == "stub"
    assert (result1.lat, result1.lng) == (result2.lat, result2.lng)


def test_stub_geocoder_differs_for_different_addresses():
    stub = StubGeocoder()
    result_a = stub.geocode("1 Main St")
    result_b = stub.geocode("2 Main St")
    assert (result_a.lat, result_a.lng) != (result_b.lat, result_b.lng)


def test_stub_geocoder_produces_plausible_coordinates():
    stub = StubGeocoder()
    result = stub.geocode("Anywhere, USA")
    assert -90 <= result.lat <= 90
    assert -180 <= result.lng <= 180


def test_stub_geocoder_returns_none_for_blank_address():
    stub = StubGeocoder()
    assert stub.geocode("") is None
    assert stub.geocode("   ") is None


def test_google_geocoder_parses_successful_response(monkeypatch):
    def fake_get(url, params=None, timeout=None):
        request = httpx.Request("GET", url, params=params)
        return httpx.Response(
            200,
            json={
                "status": "OK",
                "results": [{"geometry": {"location": {"lat": 40.1, "lng": -73.9}}}],
            },
            request=request,
        )

    monkeypatch.setattr(httpx, "get", fake_get)
    geocoder = GoogleGeocoder(api_key="fake-key")
    result = geocoder.geocode("575 Henry St, Brooklyn, NY")
    assert result == GeocodeResult(lat=40.1, lng=-73.9, source="google")


def test_google_geocoder_returns_none_on_no_results(monkeypatch):
    def fake_get(url, params=None, timeout=None):
        request = httpx.Request("GET", url, params=params)
        return httpx.Response(
            200, json={"status": "ZERO_RESULTS", "results": []}, request=request
        )

    monkeypatch.setattr(httpx, "get", fake_get)
    geocoder = GoogleGeocoder(api_key="fake-key")
    assert geocoder.geocode("not a real address") is None


def test_google_geocoder_returns_none_on_network_error(monkeypatch):
    def fake_get(url, params=None, timeout=None):
        raise httpx.ConnectError("boom")

    monkeypatch.setattr(httpx, "get", fake_get)
    geocoder = GoogleGeocoder(api_key="fake-key")
    assert geocoder.geocode("575 Henry St, Brooklyn, NY") is None


def test_fallback_geocoder_uses_stub_when_primary_fails():
    class AlwaysFailsGeocoder:
        def geocode(self, address):
            return None

    fallback = FallbackGeocoder(primary=AlwaysFailsGeocoder(), fallback=StubGeocoder())
    result = fallback.geocode("575 Henry St, Brooklyn, NY")
    assert result is not None
    assert result.source == "stub"


def test_fallback_geocoder_prefers_primary_result():
    class AlwaysSucceedsGeocoder:
        def geocode(self, address):
            return GeocodeResult(lat=1.0, lng=2.0, source="google")

    fallback = FallbackGeocoder(primary=AlwaysSucceedsGeocoder(), fallback=StubGeocoder())
    result = fallback.geocode("anywhere")
    assert result == GeocodeResult(lat=1.0, lng=2.0, source="google")


def test_haversine_distance_zero_for_identical_points():
    assert haversine_distance_miles(40.0, -73.0, 40.0, -73.0) == pytest.approx(0.0)


def test_haversine_distance_known_value():
    # Roughly the straight-line distance between Brooklyn and Manhattan
    # landmarks used elsewhere in these tests (~2-3 miles).
    distance = haversine_distance_miles(40.6830, -73.9480, 40.6975, -73.9204)
    assert 1.0 < distance < 3.5
