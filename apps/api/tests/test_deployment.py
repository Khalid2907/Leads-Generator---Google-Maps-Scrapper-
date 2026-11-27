"""Regression checks for the hosted staging boundary and infrastructure probe."""

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import AppMode, Settings
from app.main import create_app


def test_production_requires_a_durable_authenticated_workspace() -> None:
    with pytest.raises(RuntimeError, match="durable workspace storage and workspace authentication"):
        create_app(Settings(environment="production"))


def test_staging_requires_a_gateway_token() -> None:
    with pytest.raises(RuntimeError, match="STAGING_GATEWAY_TOKEN"):
        create_app(Settings(environment="staging", staging_gateway_token=None))


def test_staging_routes_require_the_gateway_except_health() -> None:
    token = "test-gateway-token-with-at-least-32-characters"
    config = Settings(
        app_mode=AppMode.DEMO,
        environment="staging",
        staging_gateway_token=SecretStr(token),
        google_places_server_key=None,
        check_infra_on_health=False,
    )
    with TestClient(create_app(config)) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/api/v1/meta").status_code == 401
        assert client.post("/api/v1/search/execute", json={}).status_code == 401
        assert client.get("/api/v1/meta", headers={"X-MapLead-Gateway-Token": "wrong"}).status_code == 401
        assert client.get("/api/v1/meta", headers={"X-MapLead-Gateway-Token": token}).status_code == 200
        assert client.get("/openapi.json", headers={"X-MapLead-Gateway-Token": token}).status_code == 404


def test_unreachable_infrastructure_degrades_health() -> None:
    config = Settings(
        check_infra_on_health=True,
        database_url="postgresql+asyncpg://maplead:maplead@127.0.0.1:1/maplead",
        redis_url="redis://127.0.0.1:1/0",
    )
    with TestClient(create_app(config)) as client:
        response = client.get("/api/v1/health")
    assert response.status_code == 503
    assert response.json()["checks"] == {"database": "unavailable", "redis": "unavailable"}
