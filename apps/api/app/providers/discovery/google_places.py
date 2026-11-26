"""Official Google Places API (New) discovery provider adapter.

Uses the Places API (New) v1 endpoints (`places:searchText` and `places/{place_id}`) with explicit
field masks mapped to SKU tiers (`pro`, `enterprise`, `enterprise_atmosphere`), rectangle location
restrictions for adaptive quadtree cells, exponential backoff with jitter on 429/5xx, and strict
ProviderDataPolicy provenance enforcement.
"""

from __future__ import annotations

import asyncio
import secrets
import time
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import httpx

from app.core.errors import ProviderAuthError, ProviderError, ProviderRateLimitError
from app.domain.enums import BusinessStatus, BusinessVerificationStatus, FieldTier
from app.domain.geo import LatLng
from app.domain.models import AreaSearchRequest, NormalizedBusiness, ProviderPage
from app.domain.normalization import (
    finalize_normalized_business,
    normalize_business_name,
    normalize_phone,
    normalize_url,
)
from app.domain.policy import GOOGLE_PLACES_POLICY, ProviderDataPolicy
from app.providers.base import FieldTierSpec, ProviderCapabilities

_PRO_PLACE_FIELDS: tuple[str, ...] = (
    "id",
    "displayName",
    "primaryType",
    "primaryTypeDisplayName",
    "types",
    "formattedAddress",
    "shortFormattedAddress",
    "addressComponents",
    "location",
    "googleMapsUri",
    "businessStatus",
)

_ENTERPRISE_EXTRA_FIELDS: tuple[str, ...] = (
    "nationalPhoneNumber",
    "internationalPhoneNumber",
    "websiteUri",
    "rating",
    "userRatingCount",
    "priceLevel",
    "regularOpeningHours",
    "currentOpeningHours",
)

_ATMOSPHERE_EXTRA_FIELDS: tuple[str, ...] = (
    "editorialSummary",
    "goodForChildren",
    "accessibilityOptions",
    "parkingOptions",
    "paymentOptions",
)


SOLUTION_ID = "gmp_git_agentskills_v1"


def _search_mask(fields: tuple[str, ...]) -> str:
    return ",".join([*(f"places.{f}" for f in fields), "nextPageToken"])


def build_search_field_mask(tier: FieldTier) -> str:
    for spec in GOOGLE_FIELD_TIERS:
        if spec.key == tier:
            return spec.google_field_mask
    return _search_mask(_PRO_PLACE_FIELDS)


def _details_mask(fields: tuple[str, ...]) -> str:
    return ",".join(fields)


GOOGLE_FIELD_TIERS: tuple[FieldTierSpec, ...] = (
    FieldTierSpec(
        key=FieldTier.PRO,
        label="Pro — name, address, location, category, status, Maps URL",
        cost_per_1000_usd=32.0,
        free_monthly_requests=5_000,
        fields=(
            "name",
            "address_full",
            "city",
            "state",
            "country_code",
            "location",
            "primary_category",
            "business_status",
            "google_maps_url",
        ),
        google_field_mask=_search_mask(_PRO_PLACE_FIELDS),
    ),
    FieldTierSpec(
        key=FieldTier.ENTERPRISE,
        label="Enterprise — adds phone, website, rating, reviews, hours, price",
        cost_per_1000_usd=35.0,
        free_monthly_requests=1_000,
        fields=(
            "name",
            "address_full",
            "city",
            "state",
            "country_code",
            "location",
            "primary_category",
            "business_status",
            "google_maps_url",
            "phone_e164",
            "phone_national",
            "website_url",
            "rating",
            "reviews_count",
            "opening_hours",
            "price_level",
        ),
        google_field_mask=_search_mask((*_PRO_PLACE_FIELDS, *_ENTERPRISE_EXTRA_FIELDS)),
    ),
    FieldTierSpec(
        key=FieldTier.ENTERPRISE_ATMOSPHERE,
        label="Enterprise + Atmosphere — adds editorial summary & attributes",
        cost_per_1000_usd=40.0,
        free_monthly_requests=1_000,
        fields=(
            "name",
            "address_full",
            "city",
            "state",
            "country_code",
            "location",
            "primary_category",
            "business_status",
            "google_maps_url",
            "phone_e164",
            "phone_national",
            "website_url",
            "rating",
            "reviews_count",
            "opening_hours",
            "price_level",
            "description",
            "attributes",
        ),
        google_field_mask=_search_mask(
            (*_PRO_PLACE_FIELDS, *_ENTERPRISE_EXTRA_FIELDS, *_ATMOSPHERE_EXTRA_FIELDS)
        ),
    ),
)

_DETAILS_MASK_BY_TIER: dict[FieldTier, str] = {
    FieldTier.PRO: _details_mask(_PRO_PLACE_FIELDS),
    FieldTier.ENTERPRISE: _details_mask((*_PRO_PLACE_FIELDS, *_ENTERPRISE_EXTRA_FIELDS)),
    FieldTier.ENTERPRISE_ATMOSPHERE: _details_mask(
        (*_PRO_PLACE_FIELDS, *_ENTERPRISE_EXTRA_FIELDS, *_ATMOSPHERE_EXTRA_FIELDS)
    ),
}

GOOGLE_PLACES_CAPABILITIES = ProviderCapabilities(
    max_results_per_query=60,
    page_size=20,
    max_pages=3,
    supports_rectangle_restriction=True,
    supports_type_filter=True,
    field_tiers=GOOGLE_FIELD_TIERS,
)

_PRICE_LEVEL_MAP: dict[str, int] = {
    "PRICE_LEVEL_FREE": 0,
    "PRICE_LEVEL_INEXPENSIVE": 1,
    "PRICE_LEVEL_MODERATE": 2,
    "PRICE_LEVEL_EXPENSIVE": 3,
    "PRICE_LEVEL_VERY_EXPENSIVE": 4,
}

_STATUS_MAP: dict[str, BusinessStatus] = {
    "OPERATIONAL": BusinessStatus.OPERATIONAL,
    "CLOSED_TEMPORARILY": BusinessStatus.CLOSED_TEMPORARILY,
    "CLOSED_PERMANENTLY": BusinessStatus.CLOSED_PERMANENTLY,
}


def _parse_address_components(
    components: list[dict[str, Any]] | None,
) -> dict[str, str | None]:
    street_number: str | None = None
    route: str | None = None
    city: str | None = None
    sublocality: str | None = None
    admin2: str | None = None
    state: str | None = None
    country_code: str | None = None
    postal_code: str | None = None

    for comp in components or ():
        types = set(comp.get("types") or ())
        long_text = comp.get("longText")
        short_text = comp.get("shortText")
        if "street_number" in types and long_text:
            street_number = str(long_text)
        elif "route" in types and long_text:
            route = str(long_text)
        elif "locality" in types and long_text:
            city = str(long_text)
        elif "sublocality_level_1" in types and long_text and not sublocality:
            sublocality = str(long_text)
        elif "administrative_area_level_2" in types and long_text and not admin2:
            admin2 = str(long_text)
        elif "administrative_area_level_1" in types and long_text:
            state = str(long_text)
        elif "country" in types and short_text:
            country_code = str(short_text).upper()
        elif "postal_code" in types and long_text:
            postal_code = str(long_text)

    street_parts = [p for p in (street_number, route) if p]
    return {
        "street": " ".join(street_parts) if street_parts else None,
        "city": city or sublocality or admin2,
        "state": state,
        "country_code": country_code,
        "postal_code": postal_code,
    }


def normalize_google_place(
    raw: dict[str, Any],
    *,
    field_tier: FieldTier,
    default_region: str = "EG",
    fetched_at: datetime | None = None,
) -> NormalizedBusiness | None:
    """Convert a Places API (New) place object into a NormalizedBusiness."""
    place_id = raw.get("id")
    loc = raw.get("location") or {}
    lat = loc.get("latitude")
    lng = loc.get("longitude")
    display_name_obj = raw.get("displayName") or {}
    name = (display_name_obj.get("text") or "").strip()
    if not place_id or lat is None or lng is None or not name:
        return None

    addr = _parse_address_components(raw.get("addressComponents"))
    region = addr["country_code"] or default_region

    raw_phone = raw.get("internationalPhoneNumber") or raw.get("nationalPhoneNumber")
    phone_e164, phone_national = normalize_phone(raw_phone, default_region=region)
    if not phone_national and raw.get("nationalPhoneNumber"):
        phone_national = str(raw["nationalPhoneNumber"]).strip()

    website_url, website_domain = normalize_url(raw.get("websiteUri"))

    primary_type_display = (raw.get("primaryTypeDisplayName") or {}).get("text")
    primary_type = raw.get("primaryType")
    types_list = [str(t) for t in (raw.get("types") or ()) if t]
    primary_category = str(
        primary_type_display or primary_type or (types_list[0] if types_list else "business")
    )

    regular_hours = raw.get("regularOpeningHours")
    current_hours = raw.get("currentOpeningHours")
    opening_hours: dict[str, Any] | None = None
    is_open_now: bool | None = None
    if isinstance(regular_hours, dict):
        opening_hours = {
            "weekday_descriptions": regular_hours.get("weekdayDescriptions") or [],
            "periods": regular_hours.get("periods") or [],
        }
        if "openNow" in regular_hours:
            is_open_now = bool(regular_hours["openNow"])
    if isinstance(current_hours, dict) and "openNow" in current_hours:
        is_open_now = bool(current_hours["openNow"])

    editorial = (raw.get("editorialSummary") or {}).get("text")
    attributes: dict[str, Any] = {}
    for attr_key in ("goodForChildren", "accessibilityOptions", "parkingOptions", "paymentOptions"):
        if raw.get(attr_key) is not None:
            attributes[attr_key] = raw[attr_key]

    price_str = raw.get("priceLevel")
    price_level = _PRICE_LEVEL_MAP.get(str(price_str)) if price_str else None
    raw_status = str(raw.get("businessStatus") or "")
    business_status = _STATUS_MAP.get(
        raw_status, BusinessStatus.OPERATIONAL if not raw_status else BusinessStatus.UNKNOWN
    )

    rating_val = raw.get("rating")
    reviews_val = raw.get("userRatingCount")

    biz = NormalizedBusiness(
        provider="google_places",
        external_id=str(place_id),
        name=name,
        name_normalized=normalize_business_name(name),
        primary_category=primary_category,
        categories=types_list,
        location=LatLng(lat=float(lat), lng=float(lng)),
        address_full=raw.get("formattedAddress") or raw.get("shortFormattedAddress"),
        street=addr["street"],
        city=addr["city"],
        state=addr["state"],
        country_code=addr["country_code"],
        postal_code=addr["postal_code"],
        description=str(editorial).strip() if editorial else None,
        google_maps_url=raw.get("googleMapsUri"),
        phone_e164=phone_e164,
        phone_national=phone_national,
        website_url=website_url,
        website_domain=website_domain,
        rating=float(rating_val) if rating_val is not None else None,
        reviews_count=int(reviews_val) if reviews_val is not None else None,
        price_level=price_level,
        opening_hours=opening_hours,
        is_open_now=is_open_now,
        business_status=business_status,
        attributes=attributes,
        verification_status=BusinessVerificationStatus.PROVIDER_REPORTED,
    )
    return finalize_normalized_business(
        biz,
        tier=field_tier,
        policy=GOOGLE_PLACES_POLICY,
        fetched_at=fetched_at or datetime.now(UTC),
    )


class GooglePlacesDiscoveryProvider:
    key: str = "google_places"
    name: str = "Google Places API (New)"
    kind: str = "discovery"
    capabilities: ProviderCapabilities = GOOGLE_PLACES_CAPABILITIES
    policy: ProviderDataPolicy = GOOGLE_PLACES_POLICY

    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str = "https://places.googleapis.com/v1",
        timeout_s: float = 15.0,
        max_retries: int = 4,
        base_backoff_s: float = 0.05,
        rps: float = 8.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = (api_key or "").strip() or None
        self._base_url = base_url.rstrip("/")
        self._timeout_s = timeout_s
        self._max_retries = max_retries
        self._base_backoff_s = base_backoff_s
        self._rps = rps
        self._client = http_client

    def is_configured(self) -> bool:
        return self._api_key is not None

    def status_message(self) -> str | None:
        if self.is_configured():
            return "Configured with server API key"
        return "GOOGLE_PLACES_SERVER_KEY is not set"

    def estimate_cost(self, requests: int, tier: FieldTier) -> float:
        spec = self.capabilities.get_tier(tier)
        return round((requests / 1000.0) * spec.cost_per_1000_usd, 4)

    def _require_key(self) -> str:
        if not self._api_key:
            raise ProviderAuthError(
                "GOOGLE_PLACES_SERVER_KEY is not configured on the server.",
                provider=self.key,
                code="provider_not_configured",
            )
        return self._api_key

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        field_mask: str,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], int]:
        api_key = self._require_key()
        url = f"{self._base_url}/{path.lstrip('/')}"
        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": field_mask,
            "X-Goog-Maps-Solution-ID": SOLUTION_ID,
        }

        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self._timeout_s)
        try:
            for attempt in range(1, self._max_retries + 1):
                started = time.perf_counter()
                try:
                    resp = await client.request(
                        method,
                        url,
                        headers=headers,
                        json=json_body,
                        params=params,
                    )
                except httpx.TransportError as exc:
                    if attempt >= self._max_retries:
                        raise ProviderError(
                            f"Network error contacting Google Places API: {exc}",
                            provider=self.key,
                            code="provider_network_error",
                            retryable=True,
                        ) from exc
                    await self._sleep_backoff(attempt)
                    continue

                latency_ms = int((time.perf_counter() - started) * 1000)

                if resp.status_code == 200:
                    data = resp.json()
                    return (data if isinstance(data, dict) else {}), latency_ms

                error_msg = self._extract_error_message(resp)

                if resp.status_code in {401, 403}:
                    raise ProviderAuthError(
                        f"Google Places authentication or permission failed ({resp.status_code}): {error_msg}",
                        provider=self.key,
                        http_status=resp.status_code,
                    )

                if resp.status_code == 429:
                    if attempt >= self._max_retries:
                        raise ProviderRateLimitError(
                            f"Google Places rate limit exceeded (429): {error_msg}",
                            provider=self.key,
                            http_status=429,
                            retryable=True,
                        )
                    retry_after = self._parse_retry_after(resp.headers.get("Retry-After"))
                    await self._sleep_backoff(attempt, override_s=retry_after)
                    continue

                if resp.status_code in {500, 502, 503, 504}:
                    if attempt >= self._max_retries:
                        raise ProviderError(
                            f"Google Places upstream server error ({resp.status_code}): {error_msg}",
                            provider=self.key,
                            http_status=resp.status_code,
                            retryable=True,
                        )
                    await self._sleep_backoff(attempt)
                    continue

                raise ProviderError(
                    f"Google Places request rejected ({resp.status_code}): {error_msg}",
                    provider=self.key,
                    http_status=resp.status_code,
                    retryable=False,
                )

            raise ProviderError(
                "Exhausted retry budget contacting Google Places API",
                provider=self.key,
                retryable=True,
            )
        finally:
            if owns_client:
                await client.aclose()

    async def _sleep_backoff(self, attempt: int, *, override_s: float | None = None) -> None:
        if override_s is not None and override_s > 0:
            await asyncio.sleep(min(override_s, 30.0))
            return
        cap = min(30.0, self._base_backoff_s * (2 ** (attempt - 1)))
        # Full jitter using cryptographically safe integer sampling
        jitter_ratio = (secrets.randbelow(1000) + 1) / 1000.0
        await asyncio.sleep(cap * jitter_ratio)

    @staticmethod
    def _parse_retry_after(header_val: str | None) -> float | None:
        if not header_val:
            return None
        try:
            return float(header_val)
        except ValueError:
            return None

    @staticmethod
    def _extract_error_message(resp: httpx.Response) -> str:
        try:
            body = resp.json()
            if isinstance(body, dict) and isinstance(body.get("error"), dict):
                return str(body["error"].get("message") or resp.text)
        except ValueError:
            pass
        return resp.text[:300] or f"HTTP {resp.status_code}"

    async def search_cell(self, request: AreaSearchRequest) -> AsyncIterator[ProviderPage]:
        tier_spec = self.capabilities.get_tier(request.field_tier)
        page_token: str | None = request.page_token
        pages_fetched = 0

        while pages_fetched < self.capabilities.max_pages:
            body: dict[str, Any] = {
                "textQuery": request.text_query,
                "pageSize": min(request.page_size, self.capabilities.page_size),
                "languageCode": request.language_code,
                "regionCode": request.region_code,
                "locationRestriction": {
                    "rectangle": {
                        "low": {
                            "latitude": request.bbox.south,
                            "longitude": request.bbox.west,
                        },
                        "high": {
                            "latitude": request.bbox.north,
                            "longitude": request.bbox.east,
                        },
                    }
                },
            }
            if request.included_type:
                body["includedType"] = request.included_type
                body["strictTypeFiltering"] = request.strict_type_filtering
            if page_token:
                body["pageToken"] = page_token

            payload, latency_ms = await self._request_json(
                "POST",
                "places:searchText",
                field_mask=tier_spec.google_field_mask,
                json_body=body,
            )
            raw_places = payload.get("places") or []
            now = datetime.now(UTC)
            businesses: list[NormalizedBusiness] = []
            for item in raw_places:
                if isinstance(item, dict):
                    norm = normalize_google_place(
                        item,
                        field_tier=request.field_tier,
                        default_region=request.region_code,
                        fetched_at=now,
                    )
                    if norm is not None:
                        businesses.append(norm)

            next_token_raw = payload.get("nextPageToken")
            next_token = str(next_token_raw).strip() if next_token_raw else None
            pages_fetched += 1

            yield ProviderPage(
                businesses=businesses,
                next_page_token=next_token if pages_fetched < self.capabilities.max_pages else None,
                raw_count=len(raw_places),
                sku=f"places_text_search_{request.field_tier}",
                latency_ms=latency_ms,
            )

            if not next_token:
                break
            page_token = next_token

    def search_area(self, request: AreaSearchRequest) -> AsyncIterator[ProviderPage]:
        return self.search_cell(request)

    async def get_details(
        self,
        external_id: str,
        *,
        field_tier: FieldTier = FieldTier.ENTERPRISE,
        language_code: str = "en",
    ) -> NormalizedBusiness | None:
        field_mask = _DETAILS_MASK_BY_TIER[field_tier]
        payload, _latency = await self._request_json(
            "GET",
            f"places/{external_id}",
            field_mask=field_mask,
            params={"languageCode": language_code},
        )
        if not payload:
            return None
        return normalize_google_place(payload, field_tier=field_tier)


GooglePlacesProvider = GooglePlacesDiscoveryProvider
