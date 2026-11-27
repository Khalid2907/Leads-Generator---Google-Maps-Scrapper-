"""Version 1 workspace API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.api.v1.dependencies import get_registry, get_workspace_store
from app.core.config import Settings, get_settings
from app.providers.registry import ProviderRegistry
from app.schemas.api import (
    EnrichmentRunRequest,
    EnrichmentRunResponse,
    ProjectCreateRequest,
    SavedConfigCreateRequest,
)
from app.services.workspace_store import WorkspaceStore

router = APIRouter()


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
