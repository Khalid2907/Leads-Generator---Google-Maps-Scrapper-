"""Tests for Google Places API (New) provider, RBAC/security, and FastAPI v1 endpoints."""

from __future__ import annotations

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

import app.models  # noqa: F401
from app.core.config import AppMode, Settings
from app.core.errors import ProviderAuthError, ValidationAppError
from app.core.rbac import Permission, WorkspaceRole, has_permission, require_permission
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.db import Base
from app.domain.enums import FieldStateKind, FieldTier
from app.domain.geo import BBox
from app.domain.models import AreaSearchRequest
from app.main import create_app
from app.providers.discovery.google_places import SOLUTION_ID, GooglePlacesDiscoveryProvider

EXPECTED_29_TABLES = {
    "users",
    "workspaces",
    "workspace_members",
    "invitations",
    "refresh_tokens",
    "api_tokens",
    "provider_credentials",
    "projects",
    "search_configs",
    "search_jobs",
    "search_cells",
    "provider_requests",
    "businesses",
    "business_sources",
    "business_contacts",
    "leads",
    "project_leads",
    "tags",
    "lead_tags",
    "lead_notes",
    "lead_activities",
    "custom_field_definitions",
    "suppression_list",
    "enrichment_jobs",
    "enrichment_results",
    "export_templates",
    "export_jobs",
    "saved_views",
    "audit_logs",
}


def test_sqlalchemy_schema_registers_all_29_tables() -> None:
    assert set(Base.metadata.tables.keys()) == EXPECTED_29_TABLES


def test_rbac_and_security_primitives() -> None:
    assert has_permission(WorkspaceRole.VIEWER, Permission.LEADS_READ) is True
    assert has_permission(WorkspaceRole.VIEWER, Permission.SEARCH_RUN) is False
    assert has_permission(WorkspaceRole.MANAGER, Permission.SEARCH_RUN) is True
    require_permission(WorkspaceRole.OWNER, Permission.WORKSPACE_DELETE)

    hashed = hash_password("CorrectHorseBatteryStaple!2026")
    assert verify_password("CorrectHorseBatteryStaple!2026", hashed) is True
    assert verify_password("wrong", hashed) is False

    token = create_access_token("user-123", workspace_id="ws-456", role="admin")
    claims = decode_access_token(token)
    assert claims.subject == "user-123"
    assert claims.workspace_id == "ws-456"
    assert claims.role == "admin"


@pytest.mark.asyncio
async def test_google_places_provider_normalization_and_field_tiers() -> None:
    sample_response = {
        "places": [
            {
                "id": "ChIJ_test_cairo_1",
                "displayName": {"text": "Cairo Royal Dental Center"},
                "formattedAddress": "14 Tahrir St, Dokki, Giza Governorate, Egypt",
                "location": {"latitude": 30.038, "longitude": 31.212},
                "primaryType": "dentist",
                "types": ["dentist", "health"],
                "businessStatus": "OPERATIONAL",
                "googleMapsUri": "https://maps.google.com/?cid=111",
                "internationalPhoneNumber": "+20 10 9876 5432",
                "websiteUri": "https://cairoroyaldental.com",
                "rating": 4.8,
                "userRatingCount": 312,
                "addressComponents": [
                    {"longText": "Dokki", "shortText": "Dokki", "types": ["locality"]},
                    {
                        "longText": "Giza Governorate",
                        "shortText": "Giza",
                        "types": ["administrative_area_level_1"],
                    },
                    {"longText": "Egypt", "shortText": "EG", "types": ["country"]},
                ],
            }
        ]
    }

    with respx.mock(assert_all_called=True) as mock_http:
        route = mock_http.post("https://places.googleapis.com/v1/places:searchText").mock(
            return_value=httpx.Response(200, json=sample_response)
        )
        async with httpx.AsyncClient() as client:
            provider = GooglePlacesDiscoveryProvider(api_key="test-key", http_client=client)
            req = AreaSearchRequest(
                text_query="dentist",
                bbox=BBox(south=30.0, west=31.2, north=30.05, east=31.25),
                field_tier=FieldTier.PRO,
                category_key="dentist",
                included_type="dentist",
            )
            pages = [page async for page in provider.search_area(req)]

        assert route.called
        sent_headers = route.calls[0].request.headers
        assert sent_headers["X-Goog-Api-Key"] == "test-key"
        assert sent_headers["X-Goog-Maps-Solution-ID"] == SOLUTION_ID
        assert "places.id" in sent_headers["X-Goog-FieldMask"]

        assert len(pages) == 1
        biz = pages[0].businesses[0]
        assert biz.external_id == "ChIJ_test_cairo_1"
        assert biz.name == "Cairo Royal Dental Center"
        # At PRO tier, phone was NOT requested, so its state must be NOT_INVESTIGATED if absent,
        # and email/social are always NOT_INVESTIGATED from Google Places
        assert biz.field_status["email"].state == FieldStateKind.NOT_INVESTIGATED
        assert biz.field_status["social_links"].state == FieldStateKind.NOT_INVESTIGATED


@pytest.mark.asyncio
async def test_google_places_provider_fails_fast_on_403() -> None:
    with respx.mock(assert_all_called=True) as mock_http:
        mock_http.post("https://places.googleapis.com/v1/places:searchText").mock(
            return_value=httpx.Response(
                403,
                json={"error": {"message": "Places API (New) has not been used in project"}},
            )
        )
        async with httpx.AsyncClient() as client:
            provider = GooglePlacesDiscoveryProvider(api_key="bad-key", http_client=client)
            req = AreaSearchRequest(
                text_query="dentist",
                bbox=BBox(south=30.0, west=31.2, north=30.05, east=31.25),
                field_tier=FieldTier.ENTERPRISE,
            )
            with pytest.raises(ProviderAuthError):
                _ = [p async for p in provider.search_area(req)]


def test_api_phase1_contract_and_interactive_pipeline() -> None:
    settings = Settings(app_mode=AppMode.DEMO)
    app = create_app(settings)
    client = TestClient(app)

    # 1. GET /api/v1/health
    r_health = client.get("/api/v1/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"
    assert r_health.json()["mode"] == "demo"

    # 2. GET /api/v1/meta
    r_meta = client.get("/api/v1/meta")
    assert r_meta.status_code == 200
    meta = r_meta.json()
    assert meta["app_name"] == "MapLead"
    assert "demo" in meta["discovery_providers"]
    assert meta["default_provider"] == "demo"

    # 3. GET /api/v1/providers
    r_prov = client.get("/api/v1/providers")
    assert r_prov.status_code == 200
    provs = {p["key"]: p for p in r_prov.json()["items"]}
    assert "demo" in provs
    assert "google_places" in provs
    assert provs["google_places"]["policy"]["attribution"] == "Google Maps"

    # 4. GET /api/v1/categories
    r_cat = client.get("/api/v1/categories")
    assert r_cat.status_code == 200
    cats = r_cat.json()
    assert len(cats["items"]) >= 20
    assert "Healthcare" in cats["groups"]

    # 5. POST /api/v1/search/plan
    plan_payload = {
        "provider": "google_places",
        "category_key": "dentist",
        "keywords": "pediatric dentist",
        "field_tier": "enterprise",
        "areas": [
            {
                "type": "circle",
                "center": {"lat": 30.0444, "lng": 31.2357},
                "radius_m": 10000,
                "label": "Cairo 10km",
            }
        ],
    }
    r_plan = client.post("/api/v1/search/plan", json=plan_payload)
    assert r_plan.status_code == 200
    plan_data = r_plan.json()
    assert plan_data["initial_cell_m"] == 2000
    assert plan_data["cells_count"] == len(plan_data["cells"]) > 50
    assert plan_data["estimate"]["cost_per_1000_usd"] == 35.0

    # Validation error envelope check
    r_bad = client.post(
        "/api/v1/search/plan",
        json={
            "provider": "demo",
            "areas": [{"type": "circle", "center": {"lat": 30.0, "lng": 31.0}, "radius_m": 5000}],
        },
    )
    assert r_bad.status_code == 422
    assert "error" in r_bad.json()

    # 6. POST /api/v1/search/execute (Demo discovery)
    r_exec = client.post(
        "/api/v1/search/execute",
        json={
            "provider": "demo",
            "category_key": "dermatologist",
            "keywords": "skin clinic",
            "field_tier": "enterprise",
            "areas": [
                {
                    "type": "circle",
                    "center": {"lat": 30.0385, "lng": 30.9833},
                    "radius_m": 5000,
                    "label": "Sheikh Zayed",
                }
            ],
            "max_cells_to_execute": 4,
        },
    )
    assert r_exec.status_code == 200
    exec_data = r_exec.json()
    assert exec_data["job"]["status"] == "completed"
    assert len(exec_data["leads"]) > 0

    # 7. GET /api/v1/leads & Enrichment & Export
    r_leads = client.get("/api/v1/leads?has_website=false")
    assert r_leads.status_code == 200
    assert all(item["website_url"] is None for item in r_leads.json()["items"])

    r_enrich = client.post("/api/v1/enrichment/run", json={"only_with_website": True})
    assert r_enrich.status_code == 200
    assert r_enrich.json()["emails_discovered"] >= 1

    r_export = client.post("/api/v1/exports/generate", json={"format": "csv", "preset": "all"})
    assert r_export.status_code == 200
    assert r_export.json()["row_count"] > 0
    assert "Place / Business ID,Business Name" in r_export.json()["content"]


def test_live_mode_unregisters_demo_provider() -> None:
    live_settings = Settings(app_mode=AppMode.LIVE)
    app = create_app(live_settings)
    client = TestClient(app)

    r_meta = client.get("/api/v1/meta")
    assert r_meta.status_code == 200
    assert "demo" not in r_meta.json()["discovery_providers"]

    r_demo_plan = client.post(
        "/api/v1/search/plan",
        json={
            "provider": "demo",
            "category_key": "dentist",
            "areas": [{"type": "circle", "center": {"lat": 30.0, "lng": 31.0}, "radius_m": 5000}],
        },
    )
    assert r_demo_plan.status_code == 404
    assert r_demo_plan.json()["error"]["code"] == "provider_not_found"
    assert isinstance(ValidationAppError("test"), Exception)
