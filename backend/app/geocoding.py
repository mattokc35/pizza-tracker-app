"""Pluggable geocoding client (Phase 2 — Map & Location).

Structured the same way Auth0 was stubbed in Phase 0 (see app/auth.py):
until a real provider API key is configured, geocoding is handled by a
deterministic **fake** geocoder so local dev/CI always has plausible-looking
coordinates to render on the map, without requiring real credentials.

To go live with real geocoding:
1. Get a Google Maps Geocoding API key.
2. Set GEOCODING_PROVIDER=google and GOOGLE_MAPS_API_KEY=<key> in the
   environment.
3. Nothing else needs to change: get_geocoding_client() picks the real
   client automatically, and falls back to the stub if a real geocode
   attempt fails (network error, no results, etc.) so pizzeria submission
   never hard-fails because of geocoding.
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from typing import Optional, Protocol

import httpx

from app.config import settings

# Roughly centers the stub geocoder's fake coordinates on the continental
# US so stubbed pizzerias cluster somewhere map-like instead of at (0, 0).
_STUB_CENTER_LAT = 39.8283
_STUB_CENTER_LNG = -98.5795
_STUB_SPREAD_DEGREES = 8.0


@dataclass
class GeocodeResult:
    lat: float
    lng: float
    # "google" for a real provider match, "stub" for the deterministic fake
    # geocoder (no API key configured, or the real provider failed/returned
    # no results). Not persisted — informational for logs/tests.
    source: str


class GeocodingClient(Protocol):
    def geocode(self, address: str) -> Optional[GeocodeResult]:
        ...


class StubGeocoder:
    """Deterministic fake geocoder: hashes the address into a reproducible
    lat/lng so the same address always geocodes to the same point, and
    different addresses land at different (but bounded, plausible-looking)
    points. Clearly a stand-in for a real geocoding provider — never used
    once GEOCODING_PROVIDER=google with a real API key is configured.
    """

    def geocode(self, address: str) -> Optional[GeocodeResult]:
        if not address or not address.strip():
            return None
        digest = hashlib.sha256(address.strip().lower().encode("utf-8")).digest()
        # Two independent pseudo-random floats in [0, 1) derived from the
        # hash, mapped onto a +/- spread around the stub center point.
        frac_lat = int.from_bytes(digest[:8], "big") / 2**64
        frac_lng = int.from_bytes(digest[8:16], "big") / 2**64
        lat = _STUB_CENTER_LAT + (frac_lat - 0.5) * 2 * _STUB_SPREAD_DEGREES
        lng = _STUB_CENTER_LNG + (frac_lng - 0.5) * 2 * _STUB_SPREAD_DEGREES
        return GeocodeResult(lat=lat, lng=lng, source="stub")


class GoogleGeocoder:
    """Real geocoding via the Google Maps Geocoding API."""

    _ENDPOINT = "https://maps.googleapis.com/maps/api/geocode/json"

    def __init__(self, api_key: str):
        self._api_key = api_key

    def geocode(self, address: str) -> Optional[GeocodeResult]:
        if not address or not address.strip():
            return None
        try:
            response = httpx.get(
                self._ENDPOINT,
                params={"address": address, "key": self._api_key},
                timeout=5.0,
            )
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError):
            return None

        if data.get("status") != "OK" or not data.get("results"):
            return None

        location = data["results"][0]["geometry"]["location"]
        try:
            return GeocodeResult(
                lat=float(location["lat"]),
                lng=float(location["lng"]),
                source="google",
            )
        except (KeyError, TypeError, ValueError):
            return None


class FallbackGeocoder:
    """Wraps a real geocoding client; falls back to the deterministic stub
    whenever the real client can't resolve an address (no key, network
    error, no results) so pizzeria submission never hard-fails because a
    third-party geocoding API is unavailable or misbehaves."""

    def __init__(self, primary: GeocodingClient, fallback: GeocodingClient):
        self._primary = primary
        self._fallback = fallback

    def geocode(self, address: str) -> Optional[GeocodeResult]:
        result = self._primary.geocode(address)
        if result is not None:
            return result
        return self._fallback.geocode(address)


def get_geocoding_client() -> GeocodingClient:
    """Factory: returns the configured geocoding client, always falling
    back to the stub geocoder if the real provider isn't configured or
    fails."""
    if settings.geocoding_provider == "google" and settings.google_maps_api_key:
        return FallbackGeocoder(
            primary=GoogleGeocoder(settings.google_maps_api_key),
            fallback=StubGeocoder(),
        )
    return StubGeocoder()


EARTH_RADIUS_MILES = 3958.8


def haversine_distance_miles(
    lat1: float, lng1: float, lat2: float, lng2: float
) -> float:
    """Great-circle distance in miles between two lat/lng points. Used only
    as the non-Postgres (e.g. SQLite test) fallback for geo-distance
    search/sort — production queries use PostGIS (see app/crud.py)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return EARTH_RADIUS_MILES * c
