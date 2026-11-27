"""Application-scoped dependencies shared by v1 routes."""

from fastapi import Depends, Request

from app.core.config import Settings, get_settings
from app.providers.registry import ProviderRegistry, build_provider_registry
from app.services.workspace_store import WorkspaceStore


def get_registry(settings: Settings = Depends(get_settings)) -> ProviderRegistry:
    return build_provider_registry(settings)


def get_workspace_store(request: Request) -> WorkspaceStore:
    store: WorkspaceStore = request.app.state.workspace_store
    return store
