"""Tests for the Phase 9 Places import geographic grid generator."""
import pytest

from app.places_import.grid import GridCell, generate_grid


def test_generate_grid_default_bounds_covers_whole_box():
    cells = generate_grid()
    assert len(cells) > 0
    lats = [c.lat for c in cells]
    lngs = [c.lng for c in cells]
    # Every cell sits inside (or exactly on the edge of) the requested box.
    assert min(lats) >= 40.495
    assert max(lats) <= 40.916
    assert min(lngs) >= -74.26
    assert max(lngs) <= -73.70
    # The last row/column boundary itself is included (<=, not <) so the
    # box's far edge isn't silently dropped.
    assert max(lats) >= 40.916 - 0.01
    assert max(lngs) >= -73.70 - 0.02


def test_generate_grid_is_deterministic_and_pure():
    assert generate_grid() == generate_grid()


def test_generate_grid_all_cells_use_requested_radius():
    cells = generate_grid(radius_meters=500.0)
    assert all(c.radius_meters == 500.0 for c in cells)


def test_generate_grid_smaller_step_produces_more_cells():
    coarse = generate_grid(step_meters=2000.0)
    fine = generate_grid(step_meters=500.0)
    assert len(fine) > len(coarse)


def test_generate_grid_custom_small_bounds():
    bounds = {"lat_min": 40.70, "lat_max": 40.71, "lng_min": -74.00, "lng_max": -73.99}
    cells = generate_grid(bounds, radius_meters=700.0, step_meters=1000.0)
    assert len(cells) >= 1
    assert all(isinstance(c, GridCell) for c in cells)
    assert all(40.70 <= c.lat <= 40.711 for c in cells)
    assert all(-74.001 <= c.lng <= -73.99 for c in cells)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"radius_meters": 0},
        {"radius_meters": -1},
        {"step_meters": 0},
        {"step_meters": -100},
    ],
)
def test_generate_grid_rejects_non_positive_sizes(kwargs):
    with pytest.raises(ValueError):
        generate_grid(**kwargs)


def test_generate_grid_rejects_inverted_bounds():
    with pytest.raises(ValueError):
        generate_grid(
            {"lat_min": 41.0, "lat_max": 40.0, "lng_min": -74.0, "lng_max": -73.0}
        )
    with pytest.raises(ValueError):
        generate_grid(
            {"lat_min": 40.0, "lat_max": 41.0, "lng_min": -73.0, "lng_max": -74.0}
        )
