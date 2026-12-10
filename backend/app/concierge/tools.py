"""AI Concierge tool definitions + executors (Phase 6 — AI Concierge).

Each tool is a *thin* wrapper around logic that already exists and is
stable from earlier phases — no new search/recommendation algorithms are
introduced here:

- ``search_pizzerias`` composes the existing Phase 2 geo-distance query
  (``app.crud.list_pizzerias_near``), the existing geocoding client (to
  resolve a place name like "Hoboken" into lat/lng), the existing
  ``Slice.style_name`` field, and the existing Phase 5 per-attribute
  average helper (``compute_attribute_averages_for_pizzerias``).
- ``get_recommendations`` is a direct passthrough to the existing Phase 5
  hybrid recommendation engine (``app.recommendations.get_recommendations``).
- ``get_pizzeria_detail`` reuses the existing pizzeria/slice/rating lookup
  helpers already used by ``GET /pizzerias/{id}``.

Tool executors return plain JSON-serializable dicts: a list of
``items`` (pizzeria "cards") plus ``result_count``, used both as the tool
result fed back to the LLM and as the structured cards surfaced to the
frontend.
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.crud import compute_average_ratings_for_pizzerias, list_pizzerias_near
from app.geocoding import get_geocoding_client
from app.models import Pizzeria, Slice, User
from app.recommendations import (
    compute_attribute_averages_for_pizzerias,
)
from app.recommendations import (
    get_recommendations as _get_recommendations,
)

_MAX_RESULTS = 25
_DEFAULT_SEARCH_RADIUS_MILES = 5.0


def _pizzeria_card(
    pizzeria_id: uuid.UUID,
    name: str,
    address: str | None,
    lat: float | None,
    lng: float | None,
    average_rating: float | None,
    distance_miles: float | None = None,
    personalized_score: float | None = None,
    method: str | None = None,
) -> dict[str, Any]:
    return {
        "id": str(pizzeria_id),
        "name": name,
        "address": address,
        "lat": lat,
        "lng": lng,
        "average_rating": average_rating,
        "distance_miles": distance_miles,
        "personalized_score": personalized_score,
        "method": method,
    }


def search_pizzerias(db: Session, user: User, arguments: dict[str, Any]) -> dict:
    """Tool executor for ``search_pizzerias``. Supports (any combination
    of): a name substring, a free-text place name (geocoded) or explicit
    lat/lng + radius for "near me" search, a slice style substring (e.g.
    "thin crust"), and a minimum average "value" attribute score."""
    limit = min(int(arguments.get("limit") or 10), _MAX_RESULTS)
    name_query = (arguments.get("name") or "").strip()
    slice_style = (arguments.get("slice_style") or "").strip()
    min_value = arguments.get("min_value")
    lat = arguments.get("lat")
    lng = arguments.get("lng")
    radius_miles = float(arguments.get("radius_miles") or _DEFAULT_SEARCH_RADIUS_MILES)
    place_name = (arguments.get("place_name") or "").strip()

    if place_name and (lat is None or lng is None):
        geocode = get_geocoding_client().geocode(place_name)
        if geocode is not None:
            lat, lng = geocode.lat, geocode.lng

    if lat is not None and lng is not None:
        near_items, _total = list_pizzerias_near(
            db, lat=float(lat), lng=float(lng), radius_miles=radius_miles,
            page=1, page_size=100,
        )
        candidates = [
            _pizzeria_card(
                item["id"], item["name"], item["address"], item["lat"], item["lng"],
                item.get("average_rating"), distance_miles=item.get("distance_miles"),
            )
            for item in near_items
        ]
    else:
        query = db.query(Pizzeria)
        if name_query:
            query = query.filter(Pizzeria.name.ilike(f"%{name_query}%"))
        pizzerias = query.order_by(Pizzeria.created_at.desc()).limit(200).all()
        ratings = compute_average_ratings_for_pizzerias(db, [p.id for p in pizzerias])
        candidates = [
            _pizzeria_card(
                p.id, p.name, p.address, p.lat, p.lng, ratings.get(p.id)
            )
            for p in pizzerias
        ]

    if name_query and lat is not None:
        # Name was only usable as a post-filter in the geo path above.
        lowered = name_query.lower()
        candidates = [c for c in candidates if lowered in c["name"].lower()]

    if slice_style and candidates:
        candidate_ids = [uuid.UUID(c["id"]) for c in candidates]
        # Users (and the LLM's extracted argument) may write a style with
        # a hyphen ("thin-crust") or a space ("thin crust") — treat them
        # as equivalent so a hyphenated query still matches slices stored
        # with a space (or vice versa).
        style_normalized = slice_style.replace("-", " ")
        matching_ids = {
            row[0]
            for row in db.query(Slice.pizzeria_id)
            .filter(
                func.replace(Slice.style_name, "-", " ").ilike(
                    f"%{style_normalized}%"
                ),
                Slice.pizzeria_id.in_(candidate_ids),
            )
            .distinct()
        }
        candidates = [c for c in candidates if uuid.UUID(c["id"]) in matching_ids]

    if min_value is not None:
        candidate_ids = [uuid.UUID(c["id"]) for c in candidates]
        attribute_averages = compute_attribute_averages_for_pizzerias(
            db, candidate_ids
        )
        candidates = [
            c
            for c in candidates
            if attribute_averages.get(uuid.UUID(c["id"]), {}).get("value", 0)
            >= float(min_value)
        ]

    items = candidates[:limit]
    return {"items": items, "result_count": len(items)}


def get_recommendations_tool(db: Session, user: User, arguments: dict[str, Any]) -> dict:
    """Tool executor for ``get_recommendations``: direct passthrough to the
    existing Phase 5 hybrid recommendation engine."""
    limit = min(int(arguments.get("limit") or 10), _MAX_RESULTS)
    recommendations = _get_recommendations(db, user.id, limit=limit)
    items = [
        _pizzeria_card(
            rec.pizzeria.id,
            rec.pizzeria.name,
            rec.pizzeria.address,
            rec.pizzeria.lat,
            rec.pizzeria.lng,
            None,
            personalized_score=rec.personalized_score,
            method=rec.method,
        )
        for rec in recommendations
    ]
    return {"items": items, "result_count": len(items)}


def get_pizzeria_detail(db: Session, user: User, arguments: dict[str, Any]) -> dict:
    """Tool executor for ``get_pizzeria_detail``: looks a single pizzeria up
    by id or (fuzzy) name, same data already exposed by
    ``GET /pizzerias/{id}``."""
    pizzeria_id = arguments.get("pizzeria_id")
    name_query = (arguments.get("name") or "").strip()

    pizzeria: Pizzeria | None = None
    if pizzeria_id:
        try:
            pizzeria = db.get(Pizzeria, uuid.UUID(str(pizzeria_id)))
        except ValueError:
            pizzeria = None
    if pizzeria is None and name_query:
        pizzeria = (
            db.query(Pizzeria)
            .filter(Pizzeria.name.ilike(f"%{name_query}%"))
            .first()
        )

    if pizzeria is None:
        return {"items": [], "result_count": 0}

    ratings = compute_average_ratings_for_pizzerias(db, [pizzeria.id])
    item = _pizzeria_card(
        pizzeria.id, pizzeria.name, pizzeria.address, pizzeria.lat, pizzeria.lng,
        ratings.get(pizzeria.id),
    )
    return {"items": [item], "result_count": 1}


TOOL_EXECUTORS = {
    "search_pizzerias": search_pizzerias,
    "get_recommendations": get_recommendations_tool,
    "get_pizzeria_detail": get_pizzeria_detail,
}

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_pizzerias",
            "description": (
                "Search for pizzerias by name, by location (a place name "
                "like 'Hoboken, NJ', or explicit lat/lng + radius, for "
                "'near me' queries), by crust/slice style (e.g. "
                "'thin crust', 'deep dish'), and/or by a minimum average "
                "value-for-money score."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Substring to match against the pizzeria name.",
                    },
                    "place_name": {
                        "type": "string",
                        "description": (
                            "A place name (neighborhood/city/address) to "
                            "search near, e.g. 'Hoboken, NJ'."
                        ),
                    },
                    "lat": {"type": "number", "description": "Latitude to search near."},
                    "lng": {"type": "number", "description": "Longitude to search near."},
                    "radius_miles": {
                        "type": "number",
                        "description": "Search radius in miles (default 5).",
                    },
                    "slice_style": {
                        "type": "string",
                        "description": (
                            "Crust/slice style substring, e.g. 'thin crust', "
                            "'deep dish', 'Neapolitan'."
                        ),
                    },
                    "min_value": {
                        "type": "number",
                        "description": (
                            "Minimum average 'value' attribute score "
                            "(0-10 scale) a pizzeria must have."
                        ),
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Max results to return (default 10).",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_recommendations",
            "description": (
                "Get the current user's personalized 'For You' pizzeria "
                "recommendations, blending their own attribute "
                "preferences with similar users' ratings."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Max results to return (default 10).",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_pizzeria_detail",
            "description": (
                "Look up a single pizzeria's details by id or name."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "pizzeria_id": {"type": "string"},
                    "name": {"type": "string"},
                },
            },
        },
    },
]
