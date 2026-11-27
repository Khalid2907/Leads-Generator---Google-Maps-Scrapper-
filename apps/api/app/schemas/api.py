"""Pydantic v2 request/response schemas for the Phase 1 API and interactive operations."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.enums import FieldTier


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    mode: Literal["demo", "live"]
    checks: dict[str, str]


class MetaLimitsOut(BaseModel):
    max_radius_m: int
    max_areas_per_search: int
    min_cell_m: int


class MetaResponse(BaseModel):
    app_name: str
    version: str
    mode: Literal["demo", "live"]
    discovery_providers: list[str]
    default_provider: str
    limits: MetaLimitsOut


class FieldTierOut(BaseModel):
    key: FieldTier
    label: str
    cost_per_1000_usd: float
    free_monthly_requests: int
    fields: list[str]


class ProviderCapabilitiesOut(BaseModel):
    max_results_per_query: int
    page_size: int
    max_pages: int
    supports_rectangle_restriction: bool
    supports_type_filter: bool
    field_tiers: list[FieldTierOut]


class FieldGroupPolicyOut(BaseModel):
    group: str
    retention: str
    ttl_days: int | None
    exportable: bool


class ProviderPolicyOut(BaseModel):
    attribution: str
    summary: str
    field_groups: list[FieldGroupPolicyOut]


class ProviderOut(BaseModel):
    key: str
    name: str
    kind: str
    enabled: bool
    configured: bool
    status_message: str | None
    capabilities: ProviderCapabilitiesOut
    policy: ProviderPolicyOut


class ProvidersListResponse(BaseModel):
    items: list[ProviderOut]


class CategoryOut(BaseModel):
    key: str
    label: str
    group: str
    keywords: list[str]
    provider_types: dict[str, str]


class CategoriesListResponse(BaseModel):
    items: list[CategoryOut]
    groups: list[str]


class LatLngIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)


class CircleAreaIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["circle"] = "circle"
    center: LatLngIn
    radius_m: float = Field(..., ge=100.0, le=50_000.0)
    label: str | None = Field(default=None, max_length=120)


class SearchPlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str = Field(default="demo", min_length=1, max_length=64)
    category_key: str | None = Field(default=None, max_length=64)
    keywords: str | None = Field(default=None, max_length=200)
    field_tier: FieldTier = Field(default=FieldTier.ENTERPRISE)
    areas: list[CircleAreaIn] = Field(..., min_length=1, max_length=10)
    initial_cell_m: int | None = Field(default=None, ge=250, le=10_000)

    @model_validator(mode="after")
    def _validate_query_present(self) -> SearchPlanRequest:
        has_cat = bool(self.category_key and self.category_key.strip())
        has_kw = bool(self.keywords and self.keywords.strip())
        if not (has_cat or has_kw):
            raise ValueError("At least one of 'category_key' or 'keywords' must be provided")
        return self


class BBoxOut(BaseModel):
    south: float
    west: float
    north: float
    east: float


class PlannedCellOut(BaseModel):
    id: str
    area_index: int
    depth: int
    size_m: float
    bbox: BBoxOut


class RangeEstimateOut(BaseModel):
    min: float | int
    expected: float | int
    max: float | int


class CostEstimateOut(BaseModel):
    requests: RangeEstimateOut
    cost_usd: RangeEstimateOut
    cost_per_1000_usd: float
    free_monthly_requests: int
    currency: str
    assumptions: list[str]


class SearchPlanResponse(BaseModel):
    provider: str
    field_tier: FieldTier
    initial_cell_m: int
    cells: list[PlannedCellOut]
    cells_count: int
    area_km2: float
    estimate: CostEstimateOut
    coverage_notes: list[str]
    warnings: list[str]


class SearchExecuteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str = Field(default="demo", min_length=1, max_length=64)
    project_id: str | None = None
    category_key: str | None = Field(default=None, max_length=64)
    keywords: str | None = Field(default=None, max_length=200)
    field_tier: FieldTier = Field(default=FieldTier.ENTERPRISE)
    areas: list[CircleAreaIn] = Field(..., min_length=1, max_length=10)
    initial_cell_m: int | None = Field(default=None, ge=250, le=10_000)
    max_cells_to_execute: int = Field(default=16, ge=1, le=64)
    language_code: str = Field(default="en", min_length=2, max_length=8)
    region_code: str = Field(default="EG", min_length=2, max_length=4)

    @model_validator(mode="after")
    def _validate_query(self) -> SearchExecuteRequest:
        has_cat = bool(self.category_key and self.category_key.strip())
        has_kw = bool(self.keywords and self.keywords.strip())
        if not (has_cat or has_kw):
            raise ValueError("At least one of 'category_key' or 'keywords' must be provided")
        return self


class LeadContactOut(BaseModel):
    contact_type: str
    value: str
    normalized_value: str
    source: str
    discovered_at: str
    verification_status: str
    confidence: float
    is_primary: bool


class LeadNoteOut(BaseModel):
    id: str
    author_name: str
    body: str
    created_at: str


class LeadActivityOut(BaseModel):
    id: str
    actor_name: str
    activity_type: str
    summary: str
    occurred_at: str


class LeadOut(BaseModel):
    id: str
    business_id: str
    external_id: str
    provider: str
    attribution: str
    project_ids: list[str]
    name: str
    primary_category: str
    categories: list[str]
    description: str | None
    address_full: str | None
    city: str | None
    state: str | None
    country_code: str | None
    postal_code: str | None
    latitude: float | None
    longitude: float | None
    google_maps_url: str | None
    phone_e164: str | None
    phone_national: str | None
    website_url: str | None
    website_domain: str | None
    primary_email: str | None
    social_links: dict[str, str]
    rating: float | None
    reviews_count: int | None
    price_level: int | None
    opening_hours: dict[str, Any] | None
    current_open_status: bool | None
    business_status: str
    attributes: dict[str, Any]
    field_status: dict[str, dict[str, Any]]
    completeness_score: int
    verification_status: str
    # CRM fields
    status: str
    priority: str
    tags: list[str]
    assignee_id: str | None
    assignee_name: str | None
    follow_up_at: str | None
    last_contacted_at: str | None
    custom_fields: dict[str, Any]
    contacts: list[LeadContactOut]
    notes: list[LeadNoteOut]
    activities: list[LeadActivityOut]
    discovered_at: str
    updated_at: str


class SearchJobSummaryOut(BaseModel):
    id: str
    project_id: str
    provider: str
    field_tier: FieldTier
    status: str
    query_summary: str
    areas_count: int
    cells_total: int
    cells_done: int
    cells_subdivided: int
    requests_made: int
    results_raw: int
    places_in_area: int
    places_unique: int
    places_new: int
    duplicates_removed: int
    actual_cost_usd: float
    started_at: str
    finished_at: str
    warnings: list[str]


class SearchExecuteResponse(BaseModel):
    job: SearchJobSummaryOut
    leads: list[LeadOut]


class LeadsListResponse(BaseModel):
    items: list[LeadOut]
    total: int
    page: int
    page_size: int


class LeadUpdateRequest(BaseModel):
    status: str | None = None
    priority: str | None = None
    assignee_id: str | None = None
    follow_up_at: str | None = None
    tags: list[str] | None = None
    custom_fields: dict[str, Any] | None = None


class LeadNoteCreateRequest(BaseModel):
    body: str = Field(..., min_length=1, max_length=4000)
    author_name: str = Field(default="Khalid Al-Mansoor", max_length=120)


class BulkLeadsRequest(BaseModel):
    lead_ids: list[str] = Field(..., min_length=1)
    action: Literal["update_status", "set_priority", "assign", "add_tag", "delete"]
    value: str | None = None


class BulkLeadsResponse(BaseModel):
    affected: int
    action: str


class ProjectCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    description: str = Field(default="", max_length=500)
    color: str = Field(default="#4F46E5", max_length=24)


class SavedConfigCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=140)
    provider: str = Field(default="demo", max_length=40)
    category_key: str = Field(default="dentist", max_length=80)
    keywords: str = Field(default="", max_length=200)
    field_tier: FieldTier = FieldTier.ENTERPRISE
    areas: list[CircleAreaIn] = Field(..., min_length=1, max_length=10)
    filters: dict[str, Any] = Field(default_factory=dict)


class EnrichmentRunRequest(BaseModel):
    lead_ids: list[str] | None = None
    only_with_website: bool = True
    discover_emails: bool = True
    discover_socials: bool = True
    discover_domain_info: bool = True


class EnrichmentRunResponse(BaseModel):
    job_id: str
    leads_processed: int
    emails_discovered: int
    socials_discovered: int
    domains_inspected: int
    skipped_unsupported: int = 0
    notice: str | None = None
    leads: list[LeadOut]


class ExportFilters(BaseModel):
    """Same filter vocabulary as ``GET /leads`` so "export filtered" matches the table exactly."""

    q: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    status: str | None = Field(default=None, max_length=40)
    assignee_id: str | None = Field(default=None, max_length=80)
    has_phone: bool | None = None
    has_website: bool | None = None
    has_email: bool | None = None
    has_social: bool | None = None
    rating_min: float | None = Field(default=None, ge=0, le=5)
    reviews_min: int | None = Field(default=None, ge=0)
    completeness_min: int | None = Field(default=None, ge=0, le=100)


class ExportRequest(BaseModel):
    format: Literal["csv", "json", "xlsx"] = "xlsx"
    preset: Literal[
        "all",
        "selected",
        "filtered",
        "project",
        "with_phone",
        "with_website",
        "without_website",
    ] = "all"
    lead_ids: list[str] | None = Field(default=None, max_length=50_000)
    project_id: str | None = Field(default=None, max_length=80)
    filters: ExportFilters | None = None
    columns: list[str] | None = Field(default=None, max_length=60)
    include_policy_restricted: bool = Field(default=False, deprecated=True)


class ExportResponse(BaseModel):
    export_id: str
    format: str
    filename: str
    row_count: int
    included_columns: list[str]
    excluded_policy_columns: list[str]
    policy_notices: list[str]
    content: str
    mime_type: str
