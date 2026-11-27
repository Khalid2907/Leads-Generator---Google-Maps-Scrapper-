"""Version 1 leads API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.v1.dependencies import get_registry, get_workspace_store
from app.core.config import Settings, get_settings
from app.providers.registry import ProviderRegistry
from app.schemas.api import (
    BulkLeadsRequest,
    BulkLeadsResponse,
    LeadNoteCreateRequest,
    LeadOut,
    LeadsListResponse,
    LeadUpdateRequest,
)
from app.services.workspace_store import WorkspaceStore

router = APIRouter()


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
