"""Core domain data structures for normalized business records, provenance, and search requests."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.domain.enums import (
    BusinessStatus,
    BusinessVerificationStatus,
    FieldStateKind,
    FieldTier,
)
from app.domain.geo import BBox, LatLng


@dataclass(frozen=True, slots=True)
class FieldProvenance:
    state: FieldStateKind
    source: str | None = None
    checked_at: datetime | None = None
    expires_at: datetime | None = None
    confidence: float | None = None
    verification_status: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "state": str(self.state),
            "source": self.source,
            "checked_at": self.checked_at.isoformat() if self.checked_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "confidence": self.confidence,
            "verification_status": self.verification_status,
        }


@dataclass(frozen=True, slots=True)
class NormalizedContact:
    contact_type: str = "email"
    value: str = ""
    normalized_value: str = ""
    source: str = ""
    discovered_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    verification_status: str = "unverified"
    confidence: float = 0.5
    is_primary: bool = False

    @property
    def type(self) -> str:
        return self.contact_type


@dataclass(slots=True)
class NormalizedBusiness:
    provider: str
    external_id: str
    name: str
    name_normalized: str = ""
    primary_category: str = "business"
    categories: list[str] = field(default_factory=list)
    description: str | None = None
    address_full: str | None = None
    street: str | None = None
    city: str | None = None
    state: str | None = None
    country_code: str | None = None
    postal_code: str | None = None
    location: LatLng | None = None
    latitude: float | None = None
    longitude: float | None = None
    google_maps_url: str | None = None
    phone_e164: str | None = None
    phone_national: str | None = None
    website_url: str | None = None
    website_domain: str | None = None
    rating: float | None = None
    reviews_count: int | None = None
    price_level: int | None = None
    opening_hours: dict[str, Any] | None = None
    is_open_now: bool | None = None
    current_open_status: bool | None = None
    business_status: BusinessStatus = BusinessStatus.OPERATIONAL
    attributes: dict[str, Any] = field(default_factory=dict)
    field_status: dict[str, FieldProvenance] = field(default_factory=dict)
    contacts: list[NormalizedContact] = field(default_factory=list)
    completeness_score: int = 0
    verification_status: BusinessVerificationStatus = BusinessVerificationStatus.PROVIDER_REPORTED
    attribution: str = ""
    fetched_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    content_expires_at: datetime | None = None
    geo_expires_at: datetime | None = None

    def __post_init__(self) -> None:
        if self.location is not None and (self.latitude is None or self.longitude is None):
            self.latitude = self.location.lat
            self.longitude = self.location.lng
        elif self.location is None and self.latitude is not None and self.longitude is not None:
            self.location = LatLng(lat=float(self.latitude), lng=float(self.longitude))
        if self.current_open_status is None and self.is_open_now is not None:
            self.current_open_status = self.is_open_now
        elif self.is_open_now is None and self.current_open_status is not None:
            self.is_open_now = self.current_open_status


@dataclass(frozen=True, slots=True)
class AreaSearchRequest:
    bbox: BBox
    text_query: str
    field_tier: FieldTier = FieldTier.ENTERPRISE
    category_key: str | None = None
    included_type: str | None = None
    strict_type_filtering: bool = False
    language_code: str = "en"
    region_code: str = "EG"
    page_size: int = 20
    page_token: str | None = None
    cell_id: str | None = None


@dataclass(frozen=True, slots=True)
class ProviderPage:
    businesses: list[NormalizedBusiness] = field(default_factory=list)
    places: list[NormalizedBusiness] = field(default_factory=list)
    next_page_token: str | None = None
    raw_count: int = 0
    saturated: bool = False
    sku: str = ""
    latency_ms: int = 0
    request_latency_ms: int = 0
    warnings: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.businesses and not self.places:
            object.__setattr__(self, "places", list(self.businesses))
        elif self.places and not self.businesses:
            object.__setattr__(self, "businesses", list(self.places))
        if self.latency_ms and not self.request_latency_ms:
            object.__setattr__(self, "request_latency_ms", self.latency_ms)
        elif self.request_latency_ms and not self.latency_ms:
            object.__setattr__(self, "latency_ms", self.request_latency_ms)
