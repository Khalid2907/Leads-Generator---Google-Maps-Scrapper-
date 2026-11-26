"""Provider protocols, capability descriptors, and request/response structures."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol

from app.domain.enums import FieldTier
from app.domain.models import AreaSearchRequest, NormalizedBusiness, NormalizedContact, ProviderPage
from app.domain.policy import ProviderDataPolicy


@dataclass(frozen=True, slots=True)
class FieldTierSpec:
    key: FieldTier
    label: str
    cost_per_1000_usd: float
    free_monthly_requests: int
    fields: tuple[str, ...]
    google_field_mask: str = ""


@dataclass(frozen=True, slots=True)
class ProviderCapabilities:
    max_results_per_query: int
    page_size: int
    max_pages: int
    supports_rectangle_restriction: bool
    supports_type_filter: bool
    field_tiers: tuple[FieldTierSpec, ...]

    def get_tier(self, tier: FieldTier | str) -> FieldTierSpec:
        resolved = FieldTier(tier)
        for spec in self.field_tiers:
            if spec.key == resolved:
                return spec
        raise KeyError(f"Unsupported field tier '{tier}'")


class DiscoveryProvider(Protocol):
    key: str
    name: str
    kind: str
    capabilities: ProviderCapabilities
    policy: ProviderDataPolicy

    def is_configured(self) -> bool: ...

    def status_message(self) -> str | None: ...

    def search_cell(self, request: AreaSearchRequest) -> AsyncIterator[ProviderPage]: ...

    def search_area(self, request: AreaSearchRequest) -> AsyncIterator[ProviderPage]: ...

    def estimate_cost(self, requests: int, tier: FieldTier) -> float: ...

    async def get_details(
        self,
        external_id: str,
        *,
        field_tier: FieldTier = FieldTier.ENTERPRISE,
        language_code: str = "en",
    ) -> NormalizedBusiness | None: ...


class EnrichmentProvider(Protocol):
    key: str
    name: str
    supported_contact_types: frozenset[str]

    def is_configured(self) -> bool: ...

    async def enrich(self, business: NormalizedBusiness) -> list[NormalizedContact]: ...


__all__ = [
    "AreaSearchRequest",
    "DiscoveryProvider",
    "EnrichmentProvider",
    "FieldTierSpec",
    "ProviderCapabilities",
    "ProviderPage",
]
