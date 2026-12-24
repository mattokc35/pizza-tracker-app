"""One-time Google Places backfill (Phase 9).

Populates the (currently empty) map with real pizzerias across NYC +
Jersey City + Hoboken using the Google Places API (New). This is a
one-time job, not a recurring sync -- see docs/PLACES_IMPORT.md for the
full runbook (how to provision GOOGLE_PLACES_API_KEY per environment, how
to invoke this as a one-off ECS task, and the account-wide free-tier risk
note).

Pipeline (see app/places_import/{grid,client,cost}.py for the pieces this
orchestrates):
  1. Tile the metro bounding box into a grid of overlapping search circles
     (app/places_import/grid.py).
  2. Project the call count/cost BEFORE any network call
     (app/places_import/cost.py) and refuse to proceed past the
     configured/absolute ceiling unless --force is given.
  3. One Nearby Search (New) call per grid cell (app/places_import/
     client.py), deduping candidate Place IDs across overlapping cells.
  4. A light client-side name/type heuristic narrows Nearby Search's
     intentionally-broad `restaurant`/`meal_takeaway` results down to
     "actually looks like a pizzeria" before any (billed) Details call.
  5. One Place Details (New) call per unique, pizza-relevant Place ID;
     upsert into Pizzeria keyed on (source="google_places", external_id=
     place_id), attributed to the importer bot user (idempotent: a
     previously-imported place is skipped, not duplicated or overwritten).
  6. For each newly-inserted pizzeria with a photo reference, one Place
     Photo (New) call, written through the existing Phase 4 photo storage
     + Celery moderation pipeline (not a new, parallel photo path).
  7. Print an end-of-run summary (counts + actual/estimated spend).

Usage (defaults to a dry run -- no network calls, no DB writes):
    cd backend
    python -m scripts.import_places_backfill
    python -m scripts.import_places_backfill --execute
    python -m scripts.import_places_backfill --execute --max-cost-usd 15
"""
from __future__ import annotations

import argparse
import re
import sys
import time
import uuid
from dataclasses import dataclass, field

from app import database
from app.config import settings
from app.crud import ensure_importer_bot_user
from app.models import (
    PIZZA_IMPORTER_BOT_ID,
    Photo,
    PhotoStatus,
    Pizzeria,
)
from app.places_import.client import PlaceDetails, PlacesApiError, PlacesClient
from app.places_import.cost import (
    DEFAULT_MAX_COST_USD,
    CostCeilingExceeded,
    check_cost_ceiling,
    estimate_cost,
)
from app.places_import.grid import (
    DEFAULT_RADIUS_METERS,
    DEFAULT_STEP_METERS,
    NYC_METRO_BOUNDS,
    generate_grid,
)
from app.storage import get_storage_client

SOURCE_NAME = "google_places"

# Narrows Nearby Search's intentionally-broad `restaurant`/`meal_takeaway`
# results (see client.py's PIZZA_PLACE_TYPES docstring) down to places that
# actually look like pizzerias, without a second/narrower API call. A
# place qualifies if its primary type is the dedicated `pizza_restaurant`
# type, OR its name contains a pizza-ish keyword -- good enough for a
# one-time backfill; false negatives here are an accepted scope gap (see
# docs/PLACES_IMPORT.md), not a correctness bug to over-engineer around.
_PIZZA_NAME_KEYWORDS = re.compile(
    r"pizz|slice|pie\b", re.IGNORECASE
)


def _looks_like_pizzeria(
    name: str | None, primary_type: str | None, types: list[str]
) -> bool:
    if primary_type == "pizza_restaurant" or "pizza_restaurant" in types:
        return True
    return bool(name and _PIZZA_NAME_KEYWORDS.search(name))


@dataclass
class ImportSummary:
    cells_processed: int = 0
    nearby_search_calls: int = 0
    raw_candidates: int = 0
    unique_candidates: int = 0
    pizza_relevant_candidates: int = 0
    place_details_calls: int = 0
    inserted: int = 0
    skipped_existing: int = 0
    skipped_not_pizzeria_after_details: int = 0
    failed: int = 0
    photos_fetched: int = 0
    photos_failed: int = 0
    errors: list[str] = field(default_factory=list)

    def print_report(self) -> None:
        from app.places_import.cost import actual_cost

        print("\n=== Places import summary ===")
        print(f"Grid cells processed:            {self.cells_processed}")
        print(f"Nearby Search calls:              {self.nearby_search_calls}")
        print(f"Raw candidates (pre-dedupe):       {self.raw_candidates}")
        print(f"Unique candidates (post-dedupe):   {self.unique_candidates}")
        print(f"Pizza-relevant candidates:         {self.pizza_relevant_candidates}")
        print(f"Place Details calls:               {self.place_details_calls}")
        print(f"Inserted:                          {self.inserted}")
        print(f"Skipped (already imported):        {self.skipped_existing}")
        print(
            f"Skipped (not a pizzeria on detail): "
            f"{self.skipped_not_pizzeria_after_details}"
        )
        print(f"Failed:                             {self.failed}")
        print(f"Photos fetched:                     {self.photos_fetched}")
        print(f"Photos failed:                      {self.photos_failed}")
        spend = actual_cost(
            self.nearby_search_calls, self.place_details_calls, self.photos_fetched
        )
        print(
            f"Estimated actual spend (this run's calls, account-wide free "
            f"tiers permitting): ${spend:.2f}"
        )
        if self.errors:
            print(f"\n{len(self.errors)} error(s):")
            for err in self.errors[:20]:
                print(f"  - {err}")
            if len(self.errors) > 20:
                print(f"  ... and {len(self.errors) - 20} more")


def _write_photo(
    db,
    client: PlacesClient,
    pizzeria: Pizzeria,
    photo_reference: str,
    summary: ImportSummary,
) -> None:
    """Fetch one representative photo and write it through the existing
    Phase 4 storage + moderation pipeline, same as a user-submitted photo
    past the presign step: write raw bytes, create the Photo row
    `processing`, then enqueue the same `process_photo` Celery task (EXIF
    strip + AI tagging) that flips it to ready/rejected."""
    try:
        raw_bytes = client.fetch_photo_media(photo_reference)
    except PlacesApiError as exc:
        summary.photos_failed += 1
        summary.errors.append(f"photo fetch failed for {pizzeria.external_id}: {exc}")
        return

    # Place Photo media responses are JPEG in practice; fetch_photo_media
    # only returns raw bytes (no Content-Type), so this is a documented
    # simplification rather than sniffing the response.
    content_type = "image/jpeg"
    storage_key = f"photos/{uuid.uuid4()}.jpg"
    storage = get_storage_client()
    storage.write_bytes(storage_key, raw_bytes, content_type=content_type)

    photo = Photo(
        pizzeria_id=pizzeria.id,
        uploaded_by=PIZZA_IMPORTER_BOT_ID,
        storage_key=storage_key,
        content_type=content_type,
        size_bytes=len(raw_bytes),
        status=PhotoStatus.processing,
    )
    db.add(photo)
    db.commit()
    db.refresh(photo)

    from app.tasks import process_photo

    process_photo.delay(str(photo.id))
    summary.photos_fetched += 1


def run_import(
    *,
    execute: bool,
    max_cost_usd: float,
    force: bool,
    radius_meters: float,
    step_meters: float,
    estimated_unique_places: int,
    fetch_photos: bool,
    sleep_between_calls: float,
    client: PlacesClient | None = None,
    bounds: dict[str, float] | None = None,
) -> ImportSummary:
    """``client`` is normally omitted (a real PlacesClient is built from
    settings.google_places_api_key); tests inject a fake client here
    instead of mocking httpx, per the plan's testing approach of faking
    external integrations rather than adding an HTTP-mocking dependency.
    ``bounds`` likewise defaults to the real NYC_METRO_BOUNDS and only
    exists so tests can exercise a tiny grid instead of the real ~2,256
    cell one."""
    summary = ImportSummary()

    grid = generate_grid(
        bounds or NYC_METRO_BOUNDS, radius_meters=radius_meters, step_meters=step_meters
    )
    estimate = estimate_cost(
        grid_cells=len(grid), estimated_unique_places=estimated_unique_places
    )
    print(f"Grid: {len(grid)} cells (radius={radius_meters}m, step={step_meters}m)")
    print(
        f"Projected cost: ${estimate.total_cost_lower:.2f} - "
        f"${estimate.total_cost_upper:.2f} "
        f"(Nearby Search: {estimate.nearby_search_calls} calls / "
        f"${estimate.nearby_search_cost:.2f}; "
        f"Details+Photos assume {estimate.unique_candidates_lower}-"
        f"{estimate.unique_candidates_upper} unique places)"
    )

    if not execute:
        print("\nDry run only (pass --execute to make real API calls). No "
              "network calls or DB writes were made.")
        summary.cells_processed = len(grid)
        return summary

    try:
        check_cost_ceiling(estimate, max_cost_usd=max_cost_usd, force=force)
    except CostCeilingExceeded as exc:
        print(f"\nRefusing to run: {exc}", file=sys.stderr)
        sys.exit(1)

    if client is None:
        if not settings.google_places_api_key:
            print(
                "\nGOOGLE_PLACES_API_KEY is not configured; refusing to --execute.",
                file=sys.stderr,
            )
            sys.exit(1)
        client = PlacesClient(api_key=settings.google_places_api_key)

    db = database.SessionLocal()
    try:
        ensure_importer_bot_user(db)

        # Candidate Place IDs across all cells, deduped before any billed
        # Details call. Keeping one representative NearbyPlace per ID is
        # enough to run the name/type pre-filter without a Details call.
        candidates: dict[str, tuple[str | None, str | None, list[str]]] = {}
        for cell in grid:
            try:
                places = client.search_nearby(cell.lat, cell.lng, cell.radius_meters)
            except PlacesApiError as exc:
                summary.failed += 1
                summary.errors.append(f"search_nearby({cell.lat},{cell.lng}): {exc}")
                continue
            summary.nearby_search_calls += 1
            summary.cells_processed += 1
            summary.raw_candidates += len(places)
            for place in places:
                candidates.setdefault(
                    place.place_id,
                    (place.display_name, place.primary_type, place.types),
                )
            if sleep_between_calls:
                time.sleep(sleep_between_calls)

        summary.unique_candidates = len(candidates)
        pizza_relevant_ids = [
            place_id
            for place_id, (name, primary_type, types) in candidates.items()
            if _looks_like_pizzeria(name, primary_type, types)
        ]
        summary.pizza_relevant_candidates = len(pizza_relevant_ids)

        for place_id in pizza_relevant_ids:
            existing = (
                db.query(Pizzeria)
                .filter(Pizzeria.source == SOURCE_NAME, Pizzeria.external_id == place_id)
                .one_or_none()
            )
            if existing is not None:
                summary.skipped_existing += 1
                continue

            try:
                details: PlaceDetails = client.get_place_details(place_id)
            except PlacesApiError as exc:
                summary.failed += 1
                summary.errors.append(f"get_place_details({place_id}): {exc}")
                continue
            summary.place_details_calls += 1
            if sleep_between_calls:
                time.sleep(sleep_between_calls)

            if not _looks_like_pizzeria(
                details.display_name, details.primary_type, details.types
            ):
                summary.skipped_not_pizzeria_after_details += 1
                continue

            pizzeria = Pizzeria(
                name=details.display_name or "Unknown",
                address=details.formatted_address,
                lat=details.lat,
                lng=details.lng,
                source=SOURCE_NAME,
                external_id=place_id,
                created_by=PIZZA_IMPORTER_BOT_ID,
            )
            db.add(pizzeria)
            try:
                db.commit()
            except Exception as exc:  # pragma: no cover - defensive
                db.rollback()
                summary.failed += 1
                summary.errors.append(f"insert pizzeria {place_id}: {exc}")
                continue
            db.refresh(pizzeria)
            summary.inserted += 1

            if fetch_photos and details.photo_reference:
                _write_photo(db, client, pizzeria, details.photo_reference, summary)
    finally:
        db.close()

    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Make real API calls and DB writes. Default is a dry run "
        "(grid + cost projection only, no network/DB activity).",
    )
    parser.add_argument(
        "--max-cost-usd",
        type=float,
        default=DEFAULT_MAX_COST_USD,
        help=f"Soft cost ceiling in USD (default: ${DEFAULT_MAX_COST_USD:.2f}). "
        "An absolute, non-overridable ceiling also applies regardless of "
        "this flag or --force (see app/places_import/cost.py).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Proceed even if the projected upper-bound cost exceeds "
        "--max-cost-usd (still capped at the absolute ceiling).",
    )
    parser.add_argument("--radius-meters", type=float, default=DEFAULT_RADIUS_METERS)
    parser.add_argument("--step-meters", type=float, default=DEFAULT_STEP_METERS)
    parser.add_argument(
        "--estimated-unique-places",
        type=int,
        default=None,
        help="Override the rough real-world pizzeria-count assumption "
        "used for the Details/Photos cost projection (see "
        "app/places_import/cost.py's DEFAULT_ESTIMATED_UNIQUE_PLACES).",
    )
    parser.add_argument(
        "--no-photos",
        action="store_true",
        help="Skip fetching the representative photo per pizzeria (Nearby "
        "Search + Place Details still run; saves the Place Photos SKU "
        "cost).",
    )
    parser.add_argument(
        "--sleep-between-calls",
        type=float,
        default=0.1,
        help="Seconds to sleep between outbound API calls, as a simple "
        "self-imposed rate limit (default: 0.1).",
    )
    args = parser.parse_args()

    from app.places_import.cost import DEFAULT_ESTIMATED_UNIQUE_PLACES

    estimated_unique_places = (
        args.estimated_unique_places
        if args.estimated_unique_places is not None
        else DEFAULT_ESTIMATED_UNIQUE_PLACES
    )

    summary = run_import(
        execute=args.execute,
        max_cost_usd=args.max_cost_usd,
        force=args.force,
        radius_meters=args.radius_meters,
        step_meters=args.step_meters,
        estimated_unique_places=estimated_unique_places,
        fetch_photos=not args.no_photos,
        sleep_between_calls=args.sleep_between_calls,
    )
    summary.print_report()
    return 1 if summary.failed else 0


if __name__ == "__main__":
    sys.exit(main())
