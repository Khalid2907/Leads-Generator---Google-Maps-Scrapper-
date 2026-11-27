"""Version 1 search API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.v1.dependencies import get_registry, get_workspace_store
from app.core.config import Settings, get_settings
from app.core.errors import ValidationAppError
from app.domain.categories import get_category
from app.domain.estimation import estimate_search_plan
from app.domain.geo import CircleArea, LatLng, plan_grid
from app.providers.registry import ProviderRegistry
from app.schemas.api import (
    BBoxOut,
    CostEstimateOut,
    PlannedCellOut,
    RangeEstimateOut,
    SearchExecuteRequest,
    SearchExecuteResponse,
    SearchPlanRequest,
    SearchPlanResponse,
)
from app.services.workspace_store import WorkspaceStore

router = APIRouter()


def _compute_search_plan(
    payload: SearchPlanRequest,
    settings: Settings,
    registry: ProviderRegistry,
) -> SearchPlanResponse:
    provider = registry.get_discovery(payload.provider)
    if payload.category_key and get_category(payload.category_key) is None:
        raise ValidationAppError(
            f"Unknown category_key '{payload.category_key}'",
            details={"category_key": payload.category_key},
        )
    tier_spec = provider.capabilities.get_tier(payload.field_tier)
    if tier_spec is None:
        raise ValidationAppError(
            f"Field tier '{payload.field_tier}' is not supported by provider '{provider.key}'",
            details={"field_tier": str(payload.field_tier), "provider": provider.key},
        )

    circles = [
        CircleArea(
            center=LatLng(lat=a.center.lat, lng=a.center.lng),
            radius_m=a.radius_m,
            label=a.label,
        )
        for a in payload.areas
    ]
    grid_plan = plan_grid(
        circles,
        initial_cell_m=payload.initial_cell_m,
        max_cells=settings.max_planned_cells,
    )
    est = estimate_search_plan(
        grid_plan=grid_plan,
        provider_key=provider.key,
        field_tier=payload.field_tier,
        cost_per_1000_usd=tier_spec.cost_per_1000_usd,
        free_monthly_requests=tier_spec.free_monthly_requests,
        max_pages_per_cell=provider.capabilities.max_pages,
        max_results_per_query=provider.capabilities.max_results_per_query,
    )
    return SearchPlanResponse(
        provider=provider.key,
        field_tier=payload.field_tier,
        initial_cell_m=grid_plan.initial_cell_m,
        cells=[
            PlannedCellOut(
                id=c.id,
                area_index=c.area_index,
                depth=c.depth,
                size_m=c.size_m,
                bbox=BBoxOut(
                    south=round(c.bbox.south, 6),
                    west=round(c.bbox.west, 6),
                    north=round(c.bbox.north, 6),
                    east=round(c.bbox.east, 6),
                ),
            )
            for c in grid_plan.cells
        ],
        cells_count=len(grid_plan.cells),
        area_km2=round(grid_plan.area_km2, 2),
        estimate=CostEstimateOut(
            requests=RangeEstimateOut(
                min=est.estimate.requests.min,
                expected=est.estimate.requests.expected,
                max=est.estimate.requests.max,
            ),
            cost_usd=RangeEstimateOut(
                min=est.estimate.cost_usd.min,
                expected=est.estimate.cost_usd.expected,
                max=est.estimate.cost_usd.max,
            ),
            cost_per_1000_usd=est.estimate.cost_per_1000_usd,
            free_monthly_requests=est.estimate.free_monthly_requests,
            currency=est.estimate.currency,
            assumptions=est.estimate.assumptions,
        ),
        coverage_notes=est.coverage_notes,
        warnings=est.warnings,
    )


@router.post("/search/plan", response_model=SearchPlanResponse, tags=["search"])
async def plan_search_endpoint(
    payload: SearchPlanRequest,
    settings: Settings = Depends(get_settings),
    registry: ProviderRegistry = Depends(get_registry),
) -> SearchPlanResponse:
    return _compute_search_plan(payload, settings, registry)


@router.post("/search-jobs/estimate", response_model=SearchPlanResponse, tags=["search"])
async def estimate_search_job_alias(
    payload: SearchPlanRequest,
    settings: Settings = Depends(get_settings),
    registry: ProviderRegistry = Depends(get_registry),
) -> SearchPlanResponse:
    return _compute_search_plan(payload, settings, registry)


@router.post("/search/execute", response_model=SearchExecuteResponse, tags=["search"])
async def execute_search_endpoint(
    payload: SearchExecuteRequest,
    settings: Settings = Depends(get_settings),
    registry: ProviderRegistry = Depends(get_registry),
    store: WorkspaceStore = Depends(get_workspace_store),
) -> SearchExecuteResponse:
    await store.ensure_demo_seed(settings, registry)
    return await store.execute_search(payload, settings=settings, registry=registry)
