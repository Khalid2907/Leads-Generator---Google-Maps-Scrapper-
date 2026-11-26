"""Consistent application error hierarchy and FastAPI exception handlers.

Every error response returned by the API follows the Phase 1 contract:
``{"error": {"code": "string", "message": "human readable", "details": {...} | null}}``
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger
from app.domain.geo import GeoValidationError

logger = get_logger(__name__)


class AppError(Exception):
    """Base application error translated into a standard JSON error envelope."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    default_code: str = "bad_request"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        if status_code is not None:
            self.status_code = status_code
        self.details = details


class ValidationAppError(AppError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    default_code = "validation_error"


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    default_code = "not_found"


class UnauthorizedError(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_code = "unauthorized"


class ForbiddenError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = "forbidden"


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"


class ProviderError(AppError):
    """Base error raised by discovery or enrichment providers."""

    status_code = status.HTTP_502_BAD_GATEWAY
    default_code = "provider_error"

    def __init__(
        self,
        message: str,
        *,
        provider: str,
        code: str | None = None,
        status_code: int | None = None,
        http_status: int | None = None,
        retryable: bool = False,
        details: dict[str, Any] | None = None,
    ) -> None:
        merged_details: dict[str, Any] = {"provider": provider}
        if http_status is not None:
            merged_details["http_status"] = http_status
        if details:
            merged_details.update(details)
        super().__init__(
            message,
            code=code or self.default_code,
            status_code=status_code,
            details=merged_details,
        )
        self.provider = provider
        self.http_status = http_status
        self.retryable = retryable


class ProviderAuthError(ProviderError):
    """401/403 from an upstream provider — fail fast, never retry."""

    status_code = status.HTTP_502_BAD_GATEWAY
    default_code = "provider_auth_error"


class ProviderRateLimitError(ProviderError):
    """429 from an upstream provider."""

    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_code = "provider_rate_limited"


def error_envelope(
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_envelope(exc.code, exc.message, exc.details),
        )

    @app.exception_handler(GeoValidationError)
    async def _handle_geo_error(_request: Request, exc: GeoValidationError) -> JSONResponse:
        details: dict[str, Any] | None = (
            {"area_index": exc.area_index} if exc.area_index is not None else None
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=error_envelope("geo_validation_error", exc.message, details),
        )

    @app.exception_handler(RequestValidationError)
    async def _handle_request_validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {
                "loc": [str(part) for part in err.get("loc", ())],
                "msg": err.get("msg", "Invalid value"),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        first_msg = errors[0]["msg"] if errors else "Request validation failed"
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=error_envelope(
                "validation_error",
                first_msg,
                {"issues": errors},
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _handle_http_exception(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code_map = {
            status.HTTP_400_BAD_REQUEST: "bad_request",
            status.HTTP_401_UNAUTHORIZED: "unauthorized",
            status.HTTP_403_FORBIDDEN: "forbidden",
            status.HTTP_404_NOT_FOUND: "not_found",
            status.HTTP_405_METHOD_NOT_ALLOWED: "method_not_allowed",
            status.HTTP_409_CONFLICT: "conflict",
            status.HTTP_422_UNPROCESSABLE_CONTENT: "validation_error",
            status.HTTP_429_TOO_MANY_REQUESTS: "rate_limited",
        }
        code = code_map.get(exc.status_code, f"http_{exc.status_code}")
        message = str(exc.detail) if exc.detail else "HTTP error"
        return JSONResponse(
            status_code=exc.status_code,
            content=error_envelope(code, message, None),
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_exception", path=str(request.url.path), error=str(exc))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_envelope(
                "internal_error",
                "An unexpected internal error occurred.",
                None,
            ),
        )
