"""Geographic grid generation for the Places import (Phase 9).

Nearby Search (New) caps each call at 20 results with no pagination, so a
dense area (parts of Manhattan especially) needs multiple overlapping
search circles to avoid silently missing pizzerias. This module tiles a
bounding box into a grid of overlapping circles; the import script then
issues one Nearby Search call per cell and dedupes candidate Place IDs
across cells before calling Place Details.

This is a one-time backfill, not a recurring sync — the grid is a simple
pure function, not a general-purpose geo-indexing library. It's not
guaranteed to find every pizzeria in the very densest blocks; that
residual gap is accepted scope per the plan (see docs/PLACES_IMPORT.md).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

# Single bounding box covering the full import scope. NYC's own bounding
# box already geographically contains Jersey City and Hoboken (due west
# across the Hudson River), so no separate per-city boxes are needed.
# Chosen generously to include all 5 boroughs plus both New Jersey towns,
# with a small pad so edge-of-city pizzerias aren't cut off by a cell
# search radius extending just past a tight box boundary.
NYC_METRO_BOUNDS = {
    "lat_min": 40.495,
    "lat_max": 40.916,
    "lng_min": -74.26,
    "lng_max": -73.70,
}

# Nearby Search (New) accepts a radius up to 50,000m; 700m keeps each
# search circle small enough that the 20-result cap rarely binds even in
# dense neighborhoods, while 1000m step size gives ~30% overlap between
# adjacent cells so a pizzeria sitting near a cell boundary is still
# covered by at least one neighboring cell's circle.
DEFAULT_RADIUS_METERS = 700.0
DEFAULT_STEP_METERS = 1000.0

_METERS_PER_DEGREE_LAT = 111_320.0


@dataclass(frozen=True)
class GridCell:
    """One Nearby Search (New) call: a circle centered at (lat, lng)."""

    lat: float
    lng: float
    radius_meters: float


def _meters_per_degree_lng(lat_deg: float) -> float:
    """Meters per degree of longitude at a given latitude (shrinks toward
    the poles; this region's latitudes are tight enough band to use the
    same scale factor for the whole box rather than per-row)."""
    return _METERS_PER_DEGREE_LAT * math.cos(math.radians(lat_deg))


def generate_grid(
    bounds: dict[str, float] | None = None,
    radius_meters: float = DEFAULT_RADIUS_METERS,
    step_meters: float = DEFAULT_STEP_METERS,
) -> list[GridCell]:
    """Tile ``bounds`` into a row-major grid of overlapping search circles.

    Pure function (no I/O, no randomness) so it's cheap to unit test and
    to use for the dry-run cost estimate (projected call count = number of
    cells) before any real API calls happen.
    """
    if radius_meters <= 0:
        raise ValueError("radius_meters must be positive")
    if step_meters <= 0:
        raise ValueError("step_meters must be positive")

    box = bounds if bounds is not None else NYC_METRO_BOUNDS
    lat_min, lat_max = box["lat_min"], box["lat_max"]
    lng_min, lng_max = box["lng_min"], box["lng_max"]
    if lat_min >= lat_max or lng_min >= lng_max:
        raise ValueError("bounds must have lat_min < lat_max and lng_min < lng_max")

    # Longitude-degree spacing is derived once from the box's mid-latitude
    # (good enough across this region's ~0.4 degree latitude span — the
    # distortion between the northern and southern edges is a small
    # fraction of the overlap margin already built into step_meters).
    mid_lat = (lat_min + lat_max) / 2
    lat_step_deg = step_meters / _METERS_PER_DEGREE_LAT
    lng_step_deg = step_meters / _meters_per_degree_lng(mid_lat)

    cells: list[GridCell] = []
    lat = lat_min
    while lat <= lat_max:
        lng = lng_min
        while lng <= lng_max:
            cells.append(GridCell(lat=lat, lng=lng, radius_meters=radius_meters))
            lng += lng_step_deg
        lat += lat_step_deg
    return cells
