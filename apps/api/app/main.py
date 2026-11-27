"""FastAPI application factory with CORS, structured request logging, and error handling."""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from secrets import compare_digest

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import router as v1_router
from app.core.config import Settings, get_settings
from app.core.errors import error_envelope, register_exception_handlers
from app.core.logging import configure_logging, request_id_ctx
from app.services.workspace_store import WorkspaceStore


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(level=cfg.log_level, json_logs=cfg.log_json)

    environment = cfg.environment.strip().lower()
    if environment == "production":
        raise RuntimeError("Production requires durable workspace storage and workspace authentication")
    is_staging = environment == "staging"
    gateway_token = cfg.staging_gateway_token.get_secret_value() if cfg.staging_gateway_token else ""
    if is_staging:
        if len(gateway_token) < 32:
            raise RuntimeError("STAGING_GATEWAY_TOKEN must contain at least 32 characters in staging")
        if cfg.app_mode != "demo" or cfg.google_places_key_value:
            raise RuntimeError("Staging requires APP_MODE=demo and an unset GOOGLE_PLACES_SERVER_KEY")

    app = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        description=(
            "MapLead — Advanced Business Lead Generation & Intelligence Platform API. "
            "Provides adaptive quadtree spatial search planning, provider data-policy enforcement, "
            "business normalization, deduplication, CRM lead management, enrichment, and exports."
        ),
        docs_url=None if is_staging else "/docs",
        redoc_url=None if is_staging else "/redoc",
        openapi_url=None if is_staging else "/openapi.json",
    )
    app.state.workspace_store = WorkspaceStore()

    if settings is not None:
        app.dependency_overrides[get_settings] = lambda: cfg

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        # Localhost wildcard only outside production; production uses the explicit allow-list.
        allow_origin_regex=None if is_staging else r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=[
            "Content-Disposition",
            "X-Request-ID",
            "X-Export-Id",
            "X-Export-Row-Count",
            "X-Export-Excluded-Columns",
        ],
    )

    @app.middleware("http")
    async def _correlation_id_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        incoming_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        token = request_id_ctx.set(incoming_id)
        try:
            received_token = request.headers.get("X-MapLead-Gateway-Token", "")
            response: Response
            if (
                is_staging
                and (request.method, request.url.path) != ("GET", "/api/v1/health")
                and not compare_digest(received_token.encode(), gateway_token.encode())
            ):
                response = JSONResponse(
                    error_envelope("unauthorized", "A staging gateway token is required"),
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )
            else:
                response = await call_next(request)
            response.headers["X-Request-ID"] = incoming_id
            return response
        finally:
            request_id_ctx.reset(token)

    register_exception_handlers(app)
    app.include_router(v1_router)
    return app


app = create_app()
