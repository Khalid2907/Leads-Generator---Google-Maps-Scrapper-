"""Version 1 exports API endpoints."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, Response

from app.api.v1.dependencies import get_registry, get_workspace_store
from app.core.config import Settings, get_settings
from app.providers.registry import ProviderRegistry
from app.schemas.api import (
    ExportRequest,
    ExportResponse,
)
from app.services.workspace_store import WorkspaceStore

router = APIRouter()


@router.post("/exports/download", tags=["exports"])
async def download_export_endpoint(
    payload: ExportRequest,
    settings: Settings = Depends(get_settings),
    registry: ProviderRegistry = Depends(get_registry),
    store: WorkspaceStore = Depends(get_workspace_store),
) -> Response:
    """Return the export as raw file bytes (genuine XLSX / CSV / JSON) with download headers."""
    await store.ensure_demo_seed(settings, registry)
    result = await store.prepare_export_download(payload)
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
