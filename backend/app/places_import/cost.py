"""Cost/quota safety for the Phase 9 Places import.

Three Places API (New) SKUs are billed here, each with its own monthly
free-call cap (account-wide, not scoped to this job — see
docs/PLACES_IMPORT.md risk note). Prices/caps below were confirmed against
Google's official pricing page
(https://developers.google.com/maps/billing-and-pricing/pricing) at
implementation time for this plan's $0-20 budget; re-verify before running
this job again if much time has passed, since Google controls pricing.
"""
from __future__ import annotations

from dataclasses import dataclass

# (free monthly calls, price per 1000 calls above that cap)
NEARBY_SEARCH_FREE_CALLS = 5_000
NEARBY_SEARCH_PRICE_PER_1000 = 32.0
PLACE_DETAILS_FREE_CALLS = 5_000
PLACE_DETAILS_PRICE_PER_1000 = 17.0
PLACE_PHOTOS_FREE_CALLS = 1_000
PLACE_PHOTOS_PRICE_PER_1000 = 7.0

# Absolute, non-overridable backstop regardless of --max-cost-usd, as a
# safety net against a grid-parameter mistake (e.g. an accidentally tiny
# step size producing an enormous grid).
ABSOLUTE_COST_CEILING_USD = 50.0
DEFAULT_MAX_COST_USD = 20.0


def _billable_cost(call_count: int, free_calls: int, price_per_1000: float) -> float:
    billable = max(0, call_count - free_calls)
    return billable / 1000.0 * price_per_1000


def actual_cost(
    nearby_search_calls: int, place_details_calls: int, place_photos_calls: int
) -> float:
    """Cost for calls actually made during a real --execute run (as
    opposed to estimate_cost's pre-run projection). Used for the
    end-of-run summary report; assumes none of this job's own calls count
    against a monthly free cap already partly consumed by other GCP/Places
    usage this month (see docs/PLACES_IMPORT.md's risk note)."""
    return (
        _billable_cost(
            nearby_search_calls, NEARBY_SEARCH_FREE_CALLS, NEARBY_SEARCH_PRICE_PER_1000
        )
        + _billable_cost(
            place_details_calls, PLACE_DETAILS_FREE_CALLS, PLACE_DETAILS_PRICE_PER_1000
        )
        + _billable_cost(
            place_photos_calls, PLACE_PHOTOS_FREE_CALLS, PLACE_PHOTOS_PRICE_PER_1000
        )
    )


@dataclass(frozen=True)
class CostEstimate:
    """A cost projection with no real network calls made (the dry-run
    requirement). Nearby Search cost is driven by the grid size itself
    (so a grid-parameter mistake — e.g. too small a step producing a
    huge cell count — is still caught here). Place Details/Photos cost
    (billed per *unique* place, not per cell, since candidates are
    deduped locally before any Details call per the plan) is instead
    driven by ``estimated_unique_places``: a rough, operator-tunable
    real-world estimate of how many actual pizzerias exist across the
    search area, NOT derived from grid-cap-saturation arithmetic (every
    700m circle returning the full 20-result cap would imply ~10x more
    "pizza-relevant" places than plausibly exist in this metro area, so
    that saturation math makes a useless, permanently-tripped estimate).
    "upper" applies ``upper_bound_multiplier`` headroom on top of that
    estimate; "lower" uses it as-is. The real run's actual unique-place
    count after dedupe is what actually gets billed."""

    grid_cells: int
    nearby_search_calls: int
    unique_candidates_lower: int
    unique_candidates_upper: int
    nearby_search_cost: float
    place_details_cost_upper: float
    place_details_cost_lower: float
    place_photos_cost_upper: float
    place_photos_cost_lower: float

    @property
    def total_cost_upper(self) -> float:
        return (
            self.nearby_search_cost
            + self.place_details_cost_upper
            + self.place_photos_cost_upper
        )

    @property
    def total_cost_lower(self) -> float:
        return (
            self.nearby_search_cost
            + self.place_details_cost_lower
            + self.place_photos_cost_lower
        )


# Rough public estimate of the number of distinct pizzerias across NYC +
# Jersey City + Hoboken (commonly-cited press figures put NYC alone in the
# 1,500-2,000 range); override with a better number if the operator has
# one. This -- not grid-cap saturation -- is what actually bounds the
# Details/Photos call volume, since candidates are deduped/filtered down
# to pizza-relevant places locally before any billed Details call.
DEFAULT_ESTIMATED_UNIQUE_PLACES = 2_500
DEFAULT_UPPER_BOUND_MULTIPLIER = 1.5


def estimate_cost(
    grid_cells: int,
    estimated_unique_places: int = DEFAULT_ESTIMATED_UNIQUE_PLACES,
    upper_bound_multiplier: float = DEFAULT_UPPER_BOUND_MULTIPLIER,
) -> CostEstimate:
    """Project call counts/cost for a grid of ``grid_cells`` Nearby Search
    circles plus Details/Photos calls for an estimated
    ``estimated_unique_places`` deduped candidates, with no network calls.
    """
    if grid_cells < 0:
        raise ValueError("grid_cells must be non-negative")
    if estimated_unique_places < 0:
        raise ValueError("estimated_unique_places must be non-negative")
    if upper_bound_multiplier < 1.0:
        raise ValueError("upper_bound_multiplier must be >= 1.0")

    nearby_search_calls = grid_cells
    unique_candidates_lower = estimated_unique_places
    unique_candidates_upper = round(estimated_unique_places * upper_bound_multiplier)

    nearby_search_cost = _billable_cost(
        nearby_search_calls, NEARBY_SEARCH_FREE_CALLS, NEARBY_SEARCH_PRICE_PER_1000
    )
    place_details_cost_lower = _billable_cost(
        unique_candidates_lower, PLACE_DETAILS_FREE_CALLS, PLACE_DETAILS_PRICE_PER_1000
    )
    place_details_cost_upper = _billable_cost(
        unique_candidates_upper, PLACE_DETAILS_FREE_CALLS, PLACE_DETAILS_PRICE_PER_1000
    )
    # 1 photo fetched per newly inserted pizzeria at most (empty map today,
    # so every deduped candidate is "newly inserted" for this one-time run).
    place_photos_cost_lower = _billable_cost(
        unique_candidates_lower, PLACE_PHOTOS_FREE_CALLS, PLACE_PHOTOS_PRICE_PER_1000
    )
    place_photos_cost_upper = _billable_cost(
        unique_candidates_upper, PLACE_PHOTOS_FREE_CALLS, PLACE_PHOTOS_PRICE_PER_1000
    )

    return CostEstimate(
        grid_cells=grid_cells,
        nearby_search_calls=nearby_search_calls,
        unique_candidates_lower=unique_candidates_lower,
        unique_candidates_upper=unique_candidates_upper,
        nearby_search_cost=nearby_search_cost,
        place_details_cost_upper=place_details_cost_upper,
        place_details_cost_lower=place_details_cost_lower,
        place_photos_cost_upper=place_photos_cost_upper,
        place_photos_cost_lower=place_photos_cost_lower,
    )


class CostCeilingExceeded(RuntimeError):
    """Raised when a projected cost exceeds a configured/absolute ceiling."""


def check_cost_ceiling(
    estimate: CostEstimate, max_cost_usd: float, force: bool = False
) -> None:
    """Enforce the cost safety net before any --execute run.

    Always refuses outright above ABSOLUTE_COST_CEILING_USD, regardless of
    ``force`` -- that ceiling exists specifically to catch a grid-parameter
    mistake no flag should be able to override. Between ``max_cost_usd``
    and the absolute ceiling, ``force=True`` lets the operator proceed
    anyway (e.g. because they've manually judged the pessimistic upper
    bound as unrealistic for this run).
    """
    if estimate.total_cost_upper > ABSOLUTE_COST_CEILING_USD:
        raise CostCeilingExceeded(
            f"Projected upper-bound cost ${estimate.total_cost_upper:.2f} exceeds "
            f"the absolute, non-overridable ${ABSOLUTE_COST_CEILING_USD:.2f} "
            "ceiling. Reduce grid size (larger --step-meters / smaller "
            "--radius-meters / a smaller bounding box) and try again."
        )
    if estimate.total_cost_upper > max_cost_usd and not force:
        raise CostCeilingExceeded(
            f"Projected upper-bound cost ${estimate.total_cost_upper:.2f} exceeds "
            f"--max-cost-usd ${max_cost_usd:.2f}. Re-run with a larger "
            "--max-cost-usd, a smaller grid, or --force to proceed anyway "
            f"(still capped at ${ABSOLUTE_COST_CEILING_USD:.2f})."
        )
