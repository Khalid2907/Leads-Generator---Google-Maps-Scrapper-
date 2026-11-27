"""Version 1 system API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status

from app.api.v1.dependencies import get_registry
from app.core.config import Settings, get_settings
from app.domain.categories import CATEGORIES, CATEGORY_GROUPS
from app.providers.registry import ProviderRegistry
from app.schemas.api import (
    CategoriesListResponse,
    CategoryOut,
    FieldGroupPolicyOut,
    FieldTierOut,
    HealthResponse,
    MetaLimitsOut,
    MetaResponse,
    ProviderCapabilitiesOut,
    ProviderOut,
    ProviderPolicyOut,
    ProvidersListResponse,
)
from app.services.health import check_infrastructure

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["system"])
async def health_check(response: Response, settings: Settings = Depends(get_settings)) -> HealthResponse:
    checks = await check_infrastructure(settings)
    degraded = "unavailable" in checks.values()
    if degraded:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(
        status="degraded" if degraded else "ok",
        version=settings.app_version,
        mode=settings.app_mode.value,
        checks=checks,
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
