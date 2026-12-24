"""Tests for the Phase 9 Places import cost/quota safety net."""
import pytest

from app.places_import.cost import (
    ABSOLUTE_COST_CEILING_USD,
    DEFAULT_MAX_COST_USD,
    CostCeilingExceeded,
    actual_cost,
    check_cost_ceiling,
    estimate_cost,
)


def test_estimate_cost_zero_is_free():
    estimate = estimate_cost(grid_cells=0, estimated_unique_places=0)
    assert estimate.nearby_search_calls == 0
    assert estimate.total_cost_upper == 0.0
    assert estimate.total_cost_lower == 0.0


def test_estimate_cost_default_assumptions_fit_the_approved_budget():
    # The actual production grid (NYC+JC+Hoboken, default radius/step) has
    # 2,256 cells -- well under Nearby Search's 5,000/mo free cap -- and
    # the default estimated_unique_places (2,500, x1.5 upper-bound
    # headroom = 3,750) should land the projected upper-bound cost inside
    # the approved $0-20 one-time budget, matching the plan's expectation
    # that this job mostly lands within the monthly free tiers.
    estimate = estimate_cost(grid_cells=2256)
    assert estimate.nearby_search_cost == 0.0
    assert estimate.total_cost_upper <= DEFAULT_MAX_COST_USD


def test_estimate_cost_scales_with_grid_size_via_nearby_search():
    small = estimate_cost(grid_cells=100, estimated_unique_places=0)
    large = estimate_cost(grid_cells=10_000, estimated_unique_places=0)
    assert large.nearby_search_cost > small.nearby_search_cost
    assert large.total_cost_upper > small.total_cost_upper


def test_estimate_cost_scales_with_estimated_unique_places():
    small = estimate_cost(grid_cells=0, estimated_unique_places=500)
    large = estimate_cost(grid_cells=0, estimated_unique_places=3200)
    assert large.total_cost_upper > small.total_cost_upper


def test_estimate_cost_upper_bound_at_least_lower_bound():
    estimate = estimate_cost(grid_cells=2256)
    assert estimate.total_cost_upper >= estimate.total_cost_lower
    assert estimate.unique_candidates_lower <= estimate.unique_candidates_upper


@pytest.mark.parametrize(
    "kwargs",
    [
        {"grid_cells": -1},
        {"grid_cells": 0, "estimated_unique_places": -1},
        {"grid_cells": 0, "upper_bound_multiplier": 0.5},
    ],
)
def test_estimate_cost_rejects_invalid_inputs(kwargs):
    with pytest.raises(ValueError):
        estimate_cost(**kwargs)


def test_check_cost_ceiling_passes_when_under_max():
    estimate = estimate_cost(grid_cells=2256)  # the real production grid
    check_cost_ceiling(estimate, max_cost_usd=DEFAULT_MAX_COST_USD)  # no raise


def test_check_cost_ceiling_rejects_when_over_max_without_force():
    estimate = estimate_cost(grid_cells=0, estimated_unique_places=3200)
    assert estimate.total_cost_upper > DEFAULT_MAX_COST_USD
    assert estimate.total_cost_upper < ABSOLUTE_COST_CEILING_USD
    with pytest.raises(CostCeilingExceeded):
        check_cost_ceiling(estimate, max_cost_usd=DEFAULT_MAX_COST_USD)


def test_check_cost_ceiling_force_overrides_max_but_not_absolute():
    # estimated_unique_places=3200 lands strictly between the default $20
    # ceiling and the $50 absolute ceiling (see the assertions above).
    estimate = estimate_cost(grid_cells=0, estimated_unique_places=3200)
    with pytest.raises(CostCeilingExceeded):
        check_cost_ceiling(estimate, max_cost_usd=DEFAULT_MAX_COST_USD, force=False)
    # no raise
    check_cost_ceiling(estimate, max_cost_usd=DEFAULT_MAX_COST_USD, force=True)


def test_check_cost_ceiling_absolute_ceiling_cannot_be_forced():
    estimate = estimate_cost(grid_cells=0, estimated_unique_places=200_000)
    assert estimate.total_cost_upper > ABSOLUTE_COST_CEILING_USD
    with pytest.raises(CostCeilingExceeded):
        check_cost_ceiling(estimate, max_cost_usd=DEFAULT_MAX_COST_USD, force=True)


def test_actual_cost_zero_calls_is_free():
    assert actual_cost(0, 0, 0) == 0.0


def test_actual_cost_within_free_tiers_is_zero():
    assert actual_cost(2256, 2500, 1000) == 0.0


def test_actual_cost_charges_only_for_calls_over_the_free_cap():
    # 1 call over Place Photos' 1,000/mo free cap, nothing else billable.
    cost = actual_cost(0, 0, 1001)
    assert cost == pytest.approx(0.007)
