"""Version 1 API router composition."""

from fastapi import APIRouter

from app.api.v1 import exports, leads, search, system, workspace

router = APIRouter(prefix="/api/v1")
router.include_router(system.router)
router.include_router(search.router)
router.include_router(leads.router)
router.include_router(workspace.router)
router.include_router(exports.router)
