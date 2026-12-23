"""Integration tests for the Phase 9 import orchestration script
(scripts/import_places_backfill.py).

Uses a fake PlacesClient (duck-typed: search_nearby / get_place_details /
fetch_photo_media) instead of mocking httpx, per the plan's approach of
faking external integrations at the client boundary rather than adding an
HTTP-mocking dependency. Exercises the real DB (the app's in-memory SQLite
test engine, matching conftest.py's db_session fixture) so dedupe across
overlapping cells, the pizza-relevance filter, the idempotent re-run skip,
and the photo pipeline wiring are all tested against real upsert/ORM
behavior rather than mocks.
"""
import io

import pytest
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import database
from app.config import settings
from app.crud import ensure_importer_bot_user
from app.database import Base
from app.models import PIZZA_IMPORTER_BOT_ID, Photo, Pizzeria
from app.places_import.client import NearbyPlace, PlaceDetails

from scripts.import_places_backfill import run_import

# A tiny 2-cell grid (the default radius/step still generates 2 overlapping
# circles over this box) so tests never touch the real ~2,256 cell grid.
_TINY_BOUNDS = {
    "lat_min": 40.700,
    "lat_max": 40.712,
    "lng_min": -74.000,
    "lng_max": -73.985,
}


def _jpeg_bytes() -> bytes:
    img = Image.new("RGB", (40, 30), color=(200, 30, 30))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


class FakeNoResultsClient:
    def search_nearby(self, lat, lng, radius_meters):
        return []

    def get_place_details(self, place_id):  # pragma: no cover - unused
        raise AssertionError("should not be called when search returns nothing")

    def fetch_photo_media(self, photo_reference, max_width_px=800):  # pragma: no cover
        raise AssertionError("should not be called when search returns nothing")


class FakePlacesClient:
    """Returns the same candidate set for every cell (simulating
    overlapping grid circles all finding the same places), plus a
    non-pizza place that the name/type heuristic should filter out before
    any Details call."""

    def __init__(self):
        self.search_nearby_calls = 0
        self.details_calls = []
        self.photo_calls = []

    def search_nearby(self, lat, lng, radius_meters):
        self.search_nearby_calls += 1
        return [
            NearbyPlace(
                place_id="places/joes-pizza",
                display_name="Joe's Pizza",
                formatted_address="123 Pizza St, New York, NY",
                lat=40.701,
                lng=-73.998,
                primary_type="pizza_restaurant",
                types=["pizza_restaurant", "restaurant"],
                business_status="OPERATIONAL",
            ),
            NearbyPlace(
                place_id="places/downtown-deli",
                display_name="Downtown Deli",
                formatted_address="456 Main St, New York, NY",
                lat=40.702,
                lng=-73.999,
                primary_type="deli",
                types=["deli", "restaurant"],
                business_status="OPERATIONAL",
            ),
        ]

    def get_place_details(self, place_id):
        self.details_calls.append(place_id)
        assert place_id == "places/joes-pizza"  # the deli should be pre-filtered
        return PlaceDetails(
            place_id=place_id,
            display_name="Joe's Pizza",
            formatted_address="123 Pizza St, New York, NY",
            lat=40.701,
            lng=-73.998,
            primary_type="pizza_restaurant",
            types=["pizza_restaurant", "restaurant"],
            business_status="OPERATIONAL",
            rating=4.5,
            user_rating_count=1000,
            photo_reference="places/joes-pizza/photos/photo-1",
        )

    def fetch_photo_media(self, photo_reference, max_width_px=800):
        self.photo_calls.append(photo_reference)
        return _jpeg_bytes()


@pytest.fixture()
def import_db(monkeypatch, tmp_path):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(settings, "stub_storage_dir", str(tmp_path / "stub_storage"))
    monkeypatch.setattr(settings, "celery_task_always_eager", True)

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


def test_dry_run_makes_no_network_or_db_calls(import_db):
    fake_client = FakeNoResultsClient()
    summary = run_import(
        execute=False,
        max_cost_usd=20.0,
        force=False,
        radius_meters=700.0,
        step_meters=1000.0,
        estimated_unique_places=2500,
        fetch_photos=True,
        sleep_between_calls=0.0,
        client=fake_client,
        bounds=_TINY_BOUNDS,
    )
    assert summary.inserted == 0
    assert import_db.query(Pizzeria).count() == 0


def test_execute_dedupes_across_cells_and_filters_non_pizza_places(import_db):
    fake_client = FakePlacesClient()
    summary = run_import(
        execute=True,
        max_cost_usd=20.0,
        force=False,
        radius_meters=700.0,
        step_meters=1000.0,
        estimated_unique_places=2500,
        fetch_photos=True,
        sleep_between_calls=0.0,
        client=fake_client,
        bounds=_TINY_BOUNDS,
    )

    assert fake_client.search_nearby_calls >= 2  # overlapping cells
    assert summary.unique_candidates == 2  # deduped across cells
    assert summary.pizza_relevant_candidates == 1  # the deli filtered out
    assert fake_client.details_calls == ["places/joes-pizza"]
    assert summary.inserted == 1
    assert summary.failed == 0

    pizzeria = import_db.query(Pizzeria).one()
    assert pizzeria.name == "Joe's Pizza"
    assert pizzeria.source == "google_places"
    assert pizzeria.external_id == "places/joes-pizza"
    assert pizzeria.created_by == PIZZA_IMPORTER_BOT_ID

    assert fake_client.photo_calls == ["places/joes-pizza/photos/photo-1"]
    photo = import_db.query(Photo).one()
    assert photo.pizzeria_id == pizzeria.id
    assert photo.rating_id is None
    assert photo.uploaded_by == PIZZA_IMPORTER_BOT_ID
    # CELERY_TASK_ALWAYS_EAGER ran process_photo synchronously already.
    import_db.refresh(photo)
    assert photo.status.value == "ready"


def test_execute_is_idempotent_on_rerun(import_db):
    first_client = FakePlacesClient()
    run_import(
        execute=True,
        max_cost_usd=20.0,
        force=False,
        radius_meters=700.0,
        step_meters=1000.0,
        estimated_unique_places=2500,
        fetch_photos=False,
        sleep_between_calls=0.0,
        client=first_client,
        bounds=_TINY_BOUNDS,
    )
    assert import_db.query(Pizzeria).count() == 1

    second_client = FakePlacesClient()
    summary = run_import(
        execute=True,
        max_cost_usd=20.0,
        force=False,
        radius_meters=700.0,
        step_meters=1000.0,
        estimated_unique_places=2500,
        fetch_photos=False,
        sleep_between_calls=0.0,
        client=second_client,
        bounds=_TINY_BOUNDS,
    )

    # Already-imported place is skipped, not duplicated or re-fetched via
    # Details.
    assert summary.inserted == 0
    assert summary.skipped_existing == 1
    assert second_client.details_calls == []
    assert import_db.query(Pizzeria).count() == 1


def test_execute_refuses_without_api_key_when_no_client_injected(import_db, monkeypatch):
    monkeypatch.setattr(settings, "google_places_api_key", "")
    with pytest.raises(SystemExit):
        run_import(
            execute=True,
            max_cost_usd=20.0,
            force=False,
            radius_meters=700.0,
            step_meters=1000.0,
            estimated_unique_places=2500,
            fetch_photos=False,
            sleep_between_calls=0.0,
            bounds=_TINY_BOUNDS,
        )


def test_execute_refuses_over_cost_ceiling_without_force(import_db):
    fake_client = FakePlacesClient()
    with pytest.raises(SystemExit):
        run_import(
            execute=True,
            max_cost_usd=0.01,
            force=False,
            radius_meters=700.0,
            step_meters=1000.0,
            estimated_unique_places=2500,
            fetch_photos=False,
            sleep_between_calls=0.0,
            client=fake_client,
            bounds=_TINY_BOUNDS,
        )
    assert import_db.query(Pizzeria).count() == 0


def test_ensure_importer_bot_user_is_idempotent(import_db):
    bot1 = ensure_importer_bot_user(import_db)
    bot2 = ensure_importer_bot_user(import_db)
    assert bot1.id == bot2.id == PIZZA_IMPORTER_BOT_ID
