"""FastAPI v1 routes implementing the Phase 1 contract and full interactive lead pipeline."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Response
from fastapi.concurrency import run_in_threadpool

from app.core.config import Settings, get_settings
from app.core.errors import ValidationAppError
from app.domain.categories import CATEGORIES, CATEGORY_GROUPS, get_category
from app.domain.estimation import estimate_search_plan
from app.domain.geo import CircleArea, LatLng, plan_grid
from app.providers.registry import ProviderRegistry, build_provider_registry
from app.schemas.api import (
    BBoxOut,
    BulkLeadsRequest,
    BulkLeadsResponse,
    CategoriesListResponse,
    CategoryOut,
    CostEstimateOut,
    EnrichmentRunRequest,
    EnrichmentRunResponse,
    ExportRequest,
    ExportResponse,
    FieldGroupPolicyOut,
    FieldTierOut,
    HealthResponse,
    LeadNoteCreateRequest,
    LeadOut,
    LeadsListResponse,
    LeadUpdateRequest,
    MetaLimitsOut,
    MetaResponse,
    PlannedCellOut,
    ProjectCreateRequest,
    ProviderCapabilitiesOut,
    ProviderOut,
    ProviderPolicyOut,
    ProvidersListResponse,
    RangeEstimateOut,
    SavedConfigCreateRequest,
    SearchExecuteRequest,
    SearchExecuteResponse,
    SearchPlanRequest,
    SearchPlanResponse,
)
from app.services.workspace_store import WorkspaceStore, get_workspace_store

router = APIRouter(prefix="/api/v1")


def get_registry(settings: Settings = Depends(get_settings)) -> ProviderRegistry:
    return build_provider_registry(settings)


@router.get("/health", response_model=HealthResponse, tags=["system"])
async def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    check_state = "skipped" if not settings.check_infra_on_health else "ok"
    return HealthResponse(
        status="ok",
        version=settings.app_version,
        mode=settings.app_mode.value,
        checks={"database": check_state, "redis": check_state},
    )


@router.get("/meta", response_model=MetaResponse, tags=["system"])
async def get_meta(
    settings: Settings = Depends(get_settings),
    registry: ProviderRegistry = Depends(get_registry),
) -> MetaResponse:
    return MetaResponse(
        app_name=settings.app_name,
        version=settings.app_version,
        mode=settings.app_mode.value,
        discovery_providers=registry.enabled_discovery_keys(),
        default_provider=registry.default_provider_key(),
        limits=MetaLimitsOut(
            max_radius_m=settings.max_radius_m,
            max_areas_per_search=settings.max_areas_per_search,
            min_cell_m=settings.min_cell_m,
        ),
    )


@router.get("/providers", response_model=ProvidersListResponse, tags=["catalog"])
async def list_providers(
    registry: ProviderRegistry = Depends(get_registry),
) -> ProvidersListResponse:
    items: list[ProviderOut] = []
    for p in registry.list_discovery():
        caps = p.capabilities
        pol = p.policy
        items.append(
            ProviderOut(
                key=p.key,
                name=p.name,
                kind=p.kind,
                enabled=True,
                configured=p.is_configured(),
                status_message=p.status_message(),
                capabilities=ProviderCapabilitiesOut(
                    max_results_per_query=caps.max_results_per_query,
                    page_size=caps.page_size,
                    max_pages=caps.max_pages,
                    supports_rectangle_restriction=caps.supports_rectangle_restriction,
                    supports_type_filter=caps.supports_type_filter,
                    field_tiers=[
                        FieldTierOut(
                            key=t.key,
                            label=t.label,
                            cost_per_1000_usd=t.cost_per_1000_usd,
                            free_monthly_requests=t.free_monthly_requests,
                            fields=list(t.fields),
                        )
                        for t in caps.field_tiers
                    ],
                ),
                policy=ProviderPolicyOut(
                    attribution=pol.attribution,
                    summary=pol.summary,
                    field_groups=[
                        FieldGroupPolicyOut(
                            group=fg.group.value,
                            retention=fg.retention.value,
                            ttl_days=fg.ttl_days,
                            exportable=fg.exportable,
                        )
                        for fg in pol.field_groups
                    ],
                ),
            )
        )
    return ProvidersListResponse(items=items)


@router.get("/categories", response_model=CategoriesListResponse, tags=["catalog"])
async def list_categories() -> CategoriesListResponse:
    return CategoriesListResponse(
        items=[
            CategoryOut(
                key=c.key,
                label=c.label,
                group=c.group,
                keywords=list(c.keywords),
                provider_types=dict(c.provider_types),
            )
            for c in CATEGORIES
        ],
        groups=list(CATEGORY_GROUPS),
    )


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


@router.get("/leads", response_model=LeadsListResponse, tags=["leads"])
async def list_leads(
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
    city: str | None = Query(default=None),
    status: str | None = Query(default=None),
    project_id: str | None = Query(default=None),
    assignee_id: str | None = Query(default=None),
    has_phone: bool | None = Query(default=None),
    has_website: bool | None = Query(default=None),
    has_email: bool | None = Query(default=None),
    has_social: bool | None = Query(default=None),
    rating_min: float | None = Query(default=None),
    reviews_min: int | None = Query(default=None),
    completeness_min: int | None = Query(default=None),
    sort_by: str = Query(default="completeness_score"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=500),
    settings: Settings = Depends(get_settings),
    registry: ProviderRegistry = Depends(get_registry),
    store: WorkspaceStore = Depends(get_workspace_store),
) -> LeadsListResponse:
    await store.ensure_demo_seed(settings, registry)
    items, total = store.query_leads(
        q=q,
        category=category,
        city=city,
        status=status,
        project_id=project_id,
        assignee_id=assignee_id,
        has_phone=has_phone,
        has_website=has_website,
        has_email=has_email,
        has_social=has_social,
        rating_min=rating_min,
        reviews_min=reviews_min,
        completeness_min=completeness_min,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )
    return LeadsListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/leads/{lead_id}", response_model=LeadOut, tags=["leads"])
async def get_lead_detail(
    lead_id: str,
    settings: Settings = Depends(get_settings),
    registry: ProviderRegistry = Depends(get_registry),
    store: WorkspaceStore = Depends(get_workspace_store),
) -> LeadOut:
    await store.ensure_demo_seed(settings, registry)
    return store.get_lead(lead_id)


@router.patch("/leads/{lead_id}", response_model=LeadOut, tags=["leads"])
async def update_lead_endpoint(
    lead_id: str,
    payload: LeadUpdateRequest,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> LeadOut:
    return store.update_lead(lead_id, payload.model_dump(exclude_unset=True))


@router.post("/leads/{lead_id}/notes", response_model=LeadOut, tags=["leads"])
async def add_lead_note_endpoint(
    lead_id: str,
    payload: LeadNoteCreateRequest,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> LeadOut:
    return store.add_note(lead_id, payload.body, payload.author_name)


@router.post("/leads/bulk", response_model=BulkLeadsResponse, tags=["leads"])
async def bulk_leads_endpoint(
    payload: BulkLeadsRequest,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> BulkLeadsResponse:
    affected = store.bulk_action(payload.lead_ids, payload.action, payload.value)
    return BulkLeadsResponse(affected=affected, action=payload.action)


@router.get("/projects", tags=["projects"])
async def list_projects(
    settings: Settings = Depends(get_settings),
    registry: ProviderRegistry = Depends(get_registry),
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    await store.ensure_demo_seed(settings, registry)
    items = []
    for p in store.projects:
        count = sum(1 for lead in store.leads.values() if p["id"] in lead["project_ids"])
        items.append({**p, "leads_count": count})
    return {"items": items, "saved_configs": store.saved_configs}


@router.post("/projects", tags=["projects"])
async def create_project_endpoint(
    payload: ProjectCreateRequest,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    return store.create_project(payload.name, payload.description, payload.color)


@router.post("/search-configs", tags=["projects"])
async def create_saved_config_endpoint(
    payload: SavedConfigCreateRequest,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    return store.create_saved_config(payload)


@router.post("/enrichment/run", response_model=EnrichmentRunResponse, tags=["enrichment"])
async def run_enrichment_endpoint(
    payload: EnrichmentRunRequest,
    settings: Settings = Depends(get_settings),
    registry: ProviderRegistry = Depends(get_registry),
    store: WorkspaceStore = Depends(get_workspace_store),
) -> EnrichmentRunResponse:
    await store.ensure_demo_seed(settings, registry)
    res = store.run_enrichment(
        lead_ids=payload.lead_ids,
        only_with_website=payload.only_with_website,
        discover_emails=payload.discover_emails,
        discover_socials=payload.discover_socials,
        discover_domain_info=payload.discover_domain_info,
    )
    return EnrichmentRunResponse(**res)


@router.post("/exports/download", tags=["exports"])
async def download_export_endpoint(
    payload: ExportRequest,
    settings: Settings = Depends(get_settings),
    registry: ProviderRegistry = Depends(get_registry),
    store: WorkspaceStore = Depends(get_workspace_store),
) -> Response:
    """Return the export as raw file bytes (genuine XLSX / CSV / JSON) with download headers."""
    await store.ensure_demo_seed(settings, registry)
    result = await run_in_threadpool(store.build_export_file, payload)
    filename: str = result["filename"]
    return Response(
        content=result["content"],
        media_type=result["mime_type"],
        headers={
            "Content-Disposition": (
                f"attachment; filename=\"{filename}\"; filename*=UTF-8''{quote(filename)}"
            ),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Export-Id": result["export_id"],
            "X-Export-Row-Count": str(result["row_count"]),
            "X-Export-Excluded-Columns": ",".join(result["excluded_policy_columns"]),
        },
    )


@router.post("/exports/generate", response_model=ExportResponse, tags=["exports"])
async def generate_export_endpoint(
    payload: ExportRequest,
    settings: Settings = Depends(get_settings),
    registry: ProviderRegistry = Depends(get_registry),
    store: WorkspaceStore = Depends(get_workspace_store),
) -> ExportResponse:
    await store.ensure_demo_seed(settings, registry)
    return store.generate_export(payload)


@router.get("/exports/history", tags=["exports"])
async def list_export_history(
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    return {"items": store.export_history}


@router.get("/analytics/overview", tags=["analytics"])
async def get_analytics_endpoint(
    settings: Settings = Depends(get_settings),
    registry: ProviderRegistry = Depends(get_registry),
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    await store.ensure_demo_seed(settings, registry)
    return store.get_analytics_overview()


@router.get("/team", tags=["team"])
async def list_team_members(
    settings: Settings = Depends(get_settings),
    registry: ProviderRegistry = Depends(get_registry),
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    await store.ensure_demo_seed(settings, registry)
    members = []
    for m in store.team_members:
        assigned = sum(1 for lead in store.leads.values() if lead.get("assignee_id") == m["id"])
        members.append({**m, "assigned_leads": assigned})
    return {
        "workspace": {
            "id": "ws-cairo-hq",
            "name": "MapLead MENA Intelligence HQ",
            "slug": "maplead-mena-hq",
            "plan": "Enterprise Pro",
            "region": settings.default_country_region,
        },
        "members": members,
    }
