"""Search plan request & cost estimator."""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.enums import FieldTier
from app.domain.geo import GridPlan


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
            "Demo provider generates deterministic synthetic businesses locally with zero external API calls or cost.",
            "Each cell simulates 1 page of results; dense cells may simulate saturation to exercise quadtree splitting.",
        ]
    else:
        rate = cost_per_1000_usd / 1000.0
        cost_range = CostRangeEstimate(
            min=round(min_req * rate, 2),
            expected=round(expected_req * rate, 2),
            max=round(max_req * rate, 2),
        )
        assumptions = [
            "Each cell requires at least 1 request; dense cells fetch up to 3 pages and subdivide into 4 child cells.",
            f"Billed at the '{field_tier.value}' SKU (${cost_per_1000_usd:.2f} / 1k req; first {free_monthly_requests:,} req/mo free).",
            "Estimates show list price before applying your workspace's remaining monthly free tier allowance.",
        ]

    return SearchCostEstimate(
        requests=RangeEstimate(min=min_req, expected=expected_req, max=max_req),
        cost_usd=cost_range,
        cost_per_1000_usd=0.0 if is_demo else cost_per_1000_usd,
        free_monthly_requests=0 if is_demo else free_monthly_requests,
        currency="USD",
        assumptions=assumptions,
    )


@dataclass(frozen=True, slots=True)
class SearchPlanEstimateResult:
    cells_count: int
    area_km2: float
    estimate: SearchCostEstimate
    coverage_notes: list[str]
    warnings: list[str]


def estimate_search_plan(
    *,
    grid_plan: GridPlan,
    provider_key: str,
    field_tier: FieldTier,
    cost_per_1000_usd: float,
    free_monthly_requests: int,
    max_pages_per_cell: int = 3,
    max_results_per_query: int = 60,
) -> SearchPlanEstimateResult:
    is_demo = provider_key == "demo"
    cost_est = estimate_search_cost(
        cells_count=max(1, len(grid_plan.cells)),
        cost_per_1000_usd=cost_per_1000_usd,
        free_monthly_requests=free_monthly_requests,
        field_tier=field_tier,
        is_demo=is_demo,
    )
    if is_demo:
        coverage_notes = [
            "Demo provider generates deterministic synthetic [DEMO] businesses locally with zero external cost.",
            f"Adaptive quadtree lays {len(grid_plan.cells)} initial cells ({grid_plan.initial_cell_m} m) over {grid_plan.area_km2:.2f} km².",
        ]
    else:
        coverage_notes = [
            f"Google returns at most {max_results_per_query} results per query ({max_pages_per_cell} pages); dense cells subdivide automatically down to 250 m.",
            "Results depend on provider coverage — not every business is listed.",
        ]

    return SearchPlanEstimateResult(
        cells_count=len(grid_plan.cells),
        area_km2=grid_plan.area_km2,
        estimate=cost_est,
        coverage_notes=coverage_notes,
        warnings=list(grid_plan.warnings),
    )


__all__ = [
    "CostRangeEstimate",
    "RangeEstimate",
    "SearchCostEstimate",
    "SearchPlanEstimateResult",
    "estimate_search_cost",
    "estimate_search_plan",
]
