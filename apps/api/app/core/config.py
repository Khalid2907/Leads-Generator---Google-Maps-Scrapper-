"""Application configuration powered by pydantic-settings."""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from typing import Annotated

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class AppMode(StrEnum):
    DEMO = "demo"
    LIVE = "live"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "MapLead"
    app_version: str = "0.1.0"
    app_mode: AppMode = AppMode.DEMO
    environment: str = "development"
    log_level: str = "INFO"
    log_json: bool = False
    staging_gateway_token: SecretStr | None = None

    # Server / CORS
    host: str = "0.0.0.0"  # noqa: S104
    port: int = 8000
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:3001",
            "http://127.0.0.1:3001",
        ]
    )

    # Infrastructure
    database_url: str = "postgresql+asyncpg://maplead:maplead@localhost:5432/maplead"
    redis_url: str = "redis://localhost:6379/0"
    check_infra_on_health: bool = False

    # Auth / Security
    jwt_secret_key: SecretStr = SecretStr("dev-insecure-secret-change-in-production-32chars")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 30

    # Providers
    google_places_server_key: SecretStr | None = None
    google_places_base_url: str = "https://places.googleapis.com/v1"
    google_places_rps: float = 8.0
    google_places_timeout_s: float = 15.0

    # Search limits
    max_radius_m: int = 50_000
    min_radius_m: int = 100
    max_areas_per_search: int = 10
    min_cell_m: int = 250
    max_initial_cell_m: int = 10_000
    max_planned_cells: int = 2_500
    default_country_region: str = "EG"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return list(value)

    @property
    def google_places_key_value(self) -> str | None:
        if self.google_places_server_key is None:
            return None
        raw = self.google_places_server_key.get_secret_value().strip()
        return raw or None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
