"""Google Places API (New) client for the Phase 9 one-time import.

Unlike every other third-party integration in this app (geocoding, AI
tagging, concierge LLM — see those modules' docstrings), this client has
**no stub fallback**. It's only ever used by the one-time
scripts/import_places_backfill.py job, never by a normal request path, and
a stub would just hide the fact that real credentials aren't configured
for a job that's about to spend real (if small) money. The script refuses
to make real calls without a real GOOGLE_PLACES_API_KEY (see its
--dry-run flag).

Field masks below are deliberately minimal and restricted to "Pro"-tier
fields (not "Enterprise") per https://developers.google.com/maps/billing-and-pricing/pricing,
confirmed at implementation time for this plan's $0-20 budget. Field-tier
categorization is controlled by Google and can change: re-verify the
current SKU tier (Essentials IDs Only / Pro / Enterprise) for every field
in these masks before running this job again, or if Google changes
pricing.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Optional, TypeVar

import httpx

_T = TypeVar("_T")

# Retried only for transient network failures (timeouts, connection
# resets) — never for 4xx/5xx API responses (PlacesApiError), which are
# either a real bug (bad field mask, bad key) or a server-side error that
# a few retries aren't expected to fix. A handful of calls timing out
# across ~2,000+ sequential requests against a real network (especially
# Docker's networking layer) is expected and not itself a sign the job
# should abort.
_MAX_RETRIES = 3
_RETRY_BACKOFF_SECONDS = 2.0

_BASE_URL = "https://places.googleapis.com/v1"

# Nearby Search (New) — Pro tier. Keeping this to location/identity/basic
# fields (no `photos`, no `rating`/review-adjacent Atmosphere-tier data)
# minimizes candidates' per-call cost; `rating`/`userRatingCount`/`photos`
# are fetched later, once, per *deduped* unique place via Place Details
# instead of once per (overlapping) grid cell.
NEARBY_SEARCH_FIELD_MASK = (
    "places.id,places.displayName,places.formattedAddress,"
    "places.location,places.primaryType,places.types,places.businessStatus"
)

# Place Details (New) — Pro tier, fetched once per deduped Place ID.
PLACE_DETAILS_FIELD_MASK = (
    "id,displayName,formattedAddress,location,primaryType,types,"
    "businessStatus,rating,userRatingCount,photos"
)

# Place types passed as Nearby Search's includedTypes filter. "Broad with
# text" per the approved plan: cast a slightly wider net than only
# "pizza_restaurant" (not every NYC slice joint self-categorizes that
# narrowly on Google), then the import script's own name/type heuristic
# narrows further before insert.
PIZZA_PLACE_TYPES = ["pizza_restaurant", "restaurant", "meal_takeaway"]

# Nearby Search (New)'s hard per-call result cap (no pagination support).
MAX_RESULT_COUNT = 20


@dataclass
class NearbyPlace:
    place_id: str
    display_name: Optional[str]
    formatted_address: Optional[str]
    lat: Optional[float]
    lng: Optional[float]
    primary_type: Optional[str]
    types: list[str] = field(default_factory=list)
    business_status: Optional[str] = None


@dataclass
class PlaceDetails:
    place_id: str
    display_name: Optional[str]
    formatted_address: Optional[str]
    lat: Optional[float]
    lng: Optional[float]
    primary_type: Optional[str]
    types: list[str]
    business_status: Optional[str]
    rating: Optional[float]
    user_rating_count: Optional[int]
    # Raw Places (New) photo "name" reference (e.g.
    # "places/PLACE_ID/photos/PHOTO_ID"), suitable for fetch_photo_media().
    # None if Google has no photo on file for this place.
    photo_reference: Optional[str]


class PlacesApiError(RuntimeError):
    """Raised on a non-2xx response from the Places API (New)."""


def _with_retry(call: Callable[[], _T]) -> _T:
    """Runs `call`, retrying on transient network errors (timeouts,
    connection resets) with a short linear backoff. Does NOT retry
    PlacesApiError (a real 4xx/5xx API response) — only httpx.TransportError
    subclasses, which indicate the request never got a response at all."""
    last_error: httpx.TransportError | None = None
    for attempt in range(_MAX_RETRIES):
        try:
            return call()
        except httpx.TransportError as exc:
            last_error = exc
            if attempt < _MAX_RETRIES - 1:
                time.sleep(_RETRY_BACKOFF_SECONDS * (attempt + 1))
    assert last_error is not None
    raise last_error


class PlacesClient:
    """Thin synchronous wrapper over the 3 Places API (New) endpoints this
    import needs: Nearby Search, Place Details, Place Photo media."""

    def __init__(self, api_key: str, timeout: float = 10.0):
        if not api_key:
            raise ValueError("PlacesClient requires a non-empty api_key")
        self._api_key = api_key
        self._timeout = timeout

    def search_nearby(
        self, lat: float, lng: float, radius_meters: float
    ) -> list[NearbyPlace]:
        """One Nearby Search (New) call for a single grid cell circle."""
        response = _with_retry(
            lambda: httpx.post(
                f"{_BASE_URL}/places:searchNearby",
                headers={
                    "X-Goog-Api-Key": self._api_key,
                    "X-Goog-FieldMask": NEARBY_SEARCH_FIELD_MASK,
                    "Content-Type": "application/json",
                },
                json={
                    "includedTypes": PIZZA_PLACE_TYPES,
                    "maxResultCount": MAX_RESULT_COUNT,
                    "locationRestriction": {
                        "circle": {
                            "center": {"latitude": lat, "longitude": lng},
                            "radius": radius_meters,
                        }
                    },
                },
                timeout=self._timeout,
            )
        )
        if response.is_error:
            raise PlacesApiError(
                f"searchNearby failed ({response.status_code}): {response.text}"
            )
        data = response.json()
        return [_parse_nearby_place(p) for p in data.get("places", [])]

    def get_place_details(self, place_id: str) -> PlaceDetails:
        """One Place Details (New) call for a single deduped Place ID."""
        response = _with_retry(
            lambda: httpx.get(
                f"{_BASE_URL}/places/{place_id}",
                headers={
                    "X-Goog-Api-Key": self._api_key,
                    "X-Goog-FieldMask": PLACE_DETAILS_FIELD_MASK,
                },
                timeout=self._timeout,
            )
        )
        if response.is_error:
            raise PlacesApiError(
                f"getPlaceDetails({place_id}) failed "
                f"({response.status_code}): {response.text}"
            )
        return _parse_place_details(response.json())

    def fetch_photo_media(
        self, photo_reference: str, max_width_px: int = 800
    ) -> bytes:
        """One Place Photo (New) call: downloads the actual JPEG bytes for
        a photo_reference returned by get_place_details(). This is the
        endpoint that incurs the separate "Place Photo" SKU charge — the
        `photos` field on Nearby Search/Place Details responses (just a
        reference, not the image) does not."""
        response = _with_retry(
            lambda: httpx.get(
                f"{_BASE_URL}/{photo_reference}/media",
                params={"maxWidthPx": max_width_px, "key": self._api_key},
                timeout=self._timeout,
                follow_redirects=True,
            )
        )
        if response.is_error:
            raise PlacesApiError(
                f"fetchPhotoMedia({photo_reference}) failed "
                f"({response.status_code}): {response.text}"
            )
        return response.content


def _parse_nearby_place(raw: dict) -> NearbyPlace:
    location = raw.get("location") or {}
    return NearbyPlace(
        place_id=raw["id"],
        display_name=(raw.get("displayName") or {}).get("text"),
        formatted_address=raw.get("formattedAddress"),
        lat=location.get("latitude"),
        lng=location.get("longitude"),
        primary_type=raw.get("primaryType"),
        types=list(raw.get("types") or []),
        business_status=raw.get("businessStatus"),
    )


def _parse_place_details(raw: dict) -> PlaceDetails:
    location = raw.get("location") or {}
    photos = raw.get("photos") or []
    photo_reference = photos[0]["name"] if photos else None
    return PlaceDetails(
        place_id=raw["id"],
        display_name=(raw.get("displayName") or {}).get("text"),
        formatted_address=raw.get("formattedAddress"),
        lat=location.get("latitude"),
        lng=location.get("longitude"),
        primary_type=raw.get("primaryType"),
        types=list(raw.get("types") or []),
        business_status=raw.get("businessStatus"),
        rating=raw.get("rating"),
        user_rating_count=raw.get("userRatingCount"),
        photo_reference=photo_reference,
    )
