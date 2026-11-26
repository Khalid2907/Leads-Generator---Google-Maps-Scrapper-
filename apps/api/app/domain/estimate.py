"""Pre-flight request and cost estimation for area search plans."""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.enums import FieldTier


@dataclass(frozen=True, slots=True)
class RangeEstimate:
    min: int
    expected: int
    max: int


@dataclass(frozen=True, slots=True)
class CostRangeEstimate:
    min: float
    expected: float
    max: float


@dataclass(frozen=True, slots=True)
class SearchCostEstimate:
    requests: RangeEstimate
    cost_usd: CostRangeEstimate
    cost_per_1000_usd: float
    free_monthly_requests: int
    currency: str
    assumptions: list[str]


def estimate_search_cost(
    *,
    cells_count: int,
    cost_per_1000_usd: float,
    free_monthly_requests: int,
    field_tier: FieldTier,
    is_demo: bool = False,
) -> SearchCostEstimate:
    """Compute request and cost ranges for a planned grid of ``cells_count`` cells."""
    if cells_count <= 0:
        raise ValueError("cells_count must be positive")

    min_req = cells_count
    expected_req = max(cells_count, round(cells_count * 1.75))
    max_req = max(expected_req, cells_count * 5)

    if is_demo or cost_per_1000_usd <= 0.0:
        cost_range = CostRangeEstimate(min=0.0, expected=0.0, max=0.0)
        assumptions = [
            "Demo provider generates deterministic synthetic businesses locally with zero external cost.",
            "Each cell simulates 1 page of results; dense cells may simulate saturation for splitting.",
        ]
    else:
        rate = cost_per_1000_usd / 1000.0
        cost_range = CostRangeEstimate(
            min=round(min_req * rate, 2),
            expected=round(expected_req * rate, 2),
            max=round(max_req * rate, 2),
        )
        assumptions = [
            "Each cell needs >= 1 request; dense cells fetch up to 3 pages and split into 4 sub-cells.",
            (
                f"Billed at '{field_tier.value}' SKU (${cost_per_1000_usd:.2f}/1k requests; "
                f"first {free_monthly_requests:,}/mo free)."
            ),
            "Estimates show list price before applying remaining monthly free tier allowance.",
        ]

    return SearchCostEstimate(
        requests=RangeEstimate(min=min_req, expected=expected_req, max=max_req),
        cost_usd=cost_range,
        cost_per_1000_usd=0.0 if is_demo else cost_per_1000_usd,
        free_monthly_requests=0 if is_demo else free_monthly_requests,
        currency="USD",
        assumptions=assumptions,
    )
