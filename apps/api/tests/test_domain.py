"""Unit tests for domain logic: geo tiling, normalization, provider data policy, and estimation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.domain.categories import build_text_query, get_category
from app.domain.enums import FieldStateKind, FieldTier
from app.domain.estimation import estimate_search_plan
from app.domain.geo import (
    CircleArea,
    GeoValidationError,
    LatLng,
    auto_initial_cell_m,
    can_subdivide,
    haversine_m,
    plan_grid,
    point_in_circle,
    subdivide,
)
from app.domain.models import FieldProvenance, NormalizedBusiness
from app.domain.normalization import (
    compute_completeness_score,
    normalize_business_name,
    normalize_phone,
    normalize_url,
)
from app.domain.policy import (
    DEMO_POLICY,
    GOOGLE_PLACES_POLICY,
    OVERTURE_POLICY,
    FieldGroup,
    apply_policy_to_business,
    filter_exportable_fields,
    purge_expired_fields,
)


def test_haversine_and_circle_containment() -> None:
    cairo = LatLng(30.0444, 31.2357)
    giza = LatLng(30.0131, 31.2089)
    dist = haversine_m(cairo, giza)
    assert 4_000 < dist < 5_000

    circle = CircleArea(center=cairo, radius_m=5_000)
    assert point_in_circle(giza, circle) is True
    alex = LatLng(31.2001, 29.9187)
    assert point_in_circle(alex, circle) is False


def test_plan_grid_and_subdivide() -> None:
    area = CircleArea(center=LatLng(30.0444, 31.2357), radius_m=10_000, label="Cairo")
    plan = plan_grid([area])
    assert plan.initial_cell_m == auto_initial_cell_m(10_000) == 2_000
    assert 60 <= len(plan.cells) <= 110
    assert 310.0 <= plan.area_km2 <= 316.0

    first_cell = plan.cells[0]
    assert can_subdivide(first_cell) is True
    children = subdivide(first_cell)
    assert len(children) == 4
    assert all(c.depth == 1 for c in children)
    assert all(c.size_m == 1_000.0 for c in children)


def test_geo_validation_rejects_polar_and_excessive_cells() -> None:
    with pytest.raises(GeoValidationError):
        plan_grid([CircleArea(center=LatLng(84.9, 0.0), radius_m=50_000)])

    with pytest.raises(GeoValidationError):
        plan_grid(
            [CircleArea(center=LatLng(30.0, 31.0), radius_m=50_000)],
            initial_cell_m=250,
            max_cells=50,
        )


def test_phone_url_and_name_normalization() -> None:
    e164, nat = normalize_phone("010 1234 5678", default_region="EG")
    assert e164 == "+201012345678"
    assert nat is not None

    url, domain = normalize_url("www.NileDentalClinic.com/appointments")
    assert url == "https://www.niledentalclinic.com/appointments"
    assert domain == "niledentalclinic.com"

    # Arabic & English normalization
    assert normalize_business_name("  عيادة   النور  لطب الأسنان! ") == "عياده النور لطب الاسنان"
    assert normalize_business_name("Dr. El-Noor's Clinic — Cairo") == "dr el noor s clinic cairo"


def test_completeness_score_and_policy_enforcement() -> None:
    score = compute_completeness_score(
        has_name=True,
        has_category=True,
        has_address=True,
        has_coordinates=True,
        has_phone=True,
        has_website=True,
        has_email=False,
        has_social=False,
        has_rating=True,
        has_reviews=True,
        has_hours=True,
    )
    assert score == 86

    now = datetime.now(UTC)
    biz = NormalizedBusiness(
        provider="google_places",
        external_id="ChIJ12345",
        name="Nile Clinic",
        name_normalized="nile clinic",
        primary_category="clinic",
        latitude=30.04,
        longitude=31.23,
        phone_e164="+201012345678",
        website_url="https://nileclinic.eg",
        field_status={
            "phone": FieldProvenance(state=FieldStateKind.AVAILABLE, source="google_places", checked_at=now),
            "website": FieldProvenance(
                state=FieldStateKind.AVAILABLE, source="google_places", checked_at=now
            ),
            "coordinates": FieldProvenance(
                state=FieldStateKind.AVAILABLE, source="google_places", checked_at=now
            ),
        },
        fetched_at=now,
    )
    apply_policy_to_business(biz, GOOGLE_PLACES_POLICY, now=now)
    assert biz.content_expires_at == now
    assert biz.geo_expires_at == now + timedelta(days=30)

    # Google Places non-exportable fields are stripped from export rows while identifier + CRM remain
    raw_row = {
        "external_id": "ChIJ12345",
        "name": "Nile Clinic",
        "phone_e164": "+201012345678",
        "status": "interested",
        "tags": ["vip"],
    }
    filtered, removed = filter_exportable_fields(raw_row, GOOGLE_PLACES_POLICY)
    assert filtered == {"external_id": "ChIJ12345", "status": "interested", "tags": ["vip"]}
    assert "name" in removed and "phone_e164" in removed

    # Overture & Demo allow full export
    ov_filtered, ov_removed = filter_exportable_fields(raw_row, OVERTURE_POLICY)
    assert ov_removed == []
    assert ov_filtered["phone_e164"] == "+201012345678"
    assert DEMO_POLICY.policy_for_group(FieldGroup.CONTENT).exportable is True

    # Expiry purge clears transient content and sets state=RESTRICTED
    future = now + timedelta(days=31)
    purged = purge_expired_fields(biz, GOOGLE_PLACES_POLICY, now=future)
    assert "phone_e164" in purged
    assert biz.phone_e164 is None
    assert biz.latitude is None
    assert biz.field_status["phone"].state == FieldStateKind.RESTRICTED


def test_estimation_and_category_catalog() -> None:
    cat = get_category("dermatologist")
    assert cat is not None
    assert cat.provider_types["google_places"] == "doctor"
    q = build_text_query("dermatologist", "laser")
    assert "laser" in q and "dermatologist" in q

    plan = plan_grid([CircleArea(center=LatLng(30.0444, 31.2357), radius_m=5_000)])
    est = estimate_search_plan(
        grid_plan=plan,
        provider_key="google_places",
        field_tier=FieldTier.ENTERPRISE,
        cost_per_1000_usd=35.0,
        free_monthly_requests=1000,
    )
    assert est.cells_count == len(plan.cells)
    assert est.estimate.requests.min == len(plan.cells)
    assert est.estimate.requests.expected > est.estimate.requests.min
    assert est.estimate.cost_usd.expected > 0
