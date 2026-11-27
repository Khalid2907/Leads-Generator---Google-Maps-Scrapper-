"""FastAPI application factory with CORS, structured request logging, and error handling."""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import router as v1_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, request_id_ctx


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(level=cfg.log_level, json_logs=cfg.log_json)

    is_production = cfg.environment.lower() == "production"
    if is_production and "dev-insecure" in cfg.jwt_secret_key.get_secret_value():
        raise RuntimeError("JWT_SECRET_KEY must be set to a strong secret when ENVIRONMENT=production")

    app = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        description=(
            "MapLead — Advanced Business Lead Generation & Intelligence Platform API. "
            "Provides adaptive quadtree spatial search planning, provider data-policy enforcement, "
            "business normalization, deduplication, CRM lead management, enrichment, and exports."
        ),
        docs_url=None if is_production else "/docs",
        redoc_url=None if is_production else "/redoc",
    )

    if settings is not None:
        app.dependency_overrides[get_settings] = lambda: cfg

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        # Localhost wildcard only outside production; production uses the explicit allow-list.
        allow_origin_regex=None if is_production else r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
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
            response = await call_next(request)
            response.headers["X-Request-ID"] = incoming_id
            return response
        finally:
            request_id_ctx.reset(token)

    register_exception_handlers(app)
    app.include_router(v1_router)
    return app


app = create_app()
