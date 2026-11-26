"""Deterministic synthetic discovery provider for ``APP_MODE=demo``.

Rules enforced:
* Only registered when ``APP_MODE=demo`` (never available in ``APP_MODE=live``).
* Every generated business name is explicitly prefixed with ``[DEMO]`` and attributed to
  ``MapLead Synthetic Demo Dataset`` so demo records can never be confused with live businesses.
* Includes a realistic distribution of fields (some businesses with websites, some deliberately
  without websites, varying ratings and review counts) so every UI filter and export preset can
  be tested end-to-end with zero external API cost.
"""

from __future__ import annotations

import hashlib
import random
from collections.abc import AsyncIterator
from datetime import UTC, datetime

from app.domain.categories import get_category
from app.domain.enums import BusinessStatus, BusinessVerificationStatus, FieldTier
from app.domain.geo import LatLng
from app.domain.models import AreaSearchRequest, NormalizedBusiness, ProviderPage
from app.domain.normalization import (
    finalize_normalized_business,
    normalize_business_name,
    normalize_url,
)
from app.domain.policy import DEMO_POLICY, ProviderDataPolicy
from app.providers.base import FieldTierSpec, ProviderCapabilities

DEMO_FIELD_TIERS: tuple[FieldTierSpec, ...] = (
    FieldTierSpec(
        key=FieldTier.PRO,
        label="Pro (Demo — $0.00) — name, address, location, category, status",
        cost_per_1000_usd=0.0,
        free_monthly_requests=1_000_000,
        fields=(
            "name",
            "address_full",
            "city",
            "state",
            "country_code",
            "location",
            "primary_category",
            "business_status",
        ),
        google_field_mask="",
    ),
    FieldTierSpec(
        key=FieldTier.ENTERPRISE,
        label="Enterprise (Demo — $0.00) — adds phone, website, rating, reviews, hours",
        cost_per_1000_usd=0.0,
        free_monthly_requests=1_000_000,
        fields=(
            "name",
            "address_full",
            "city",
            "state",
            "country_code",
            "location",
            "primary_category",
            "business_status",
            "phone_e164",
            "phone_national",
            "website_url",
            "rating",
            "reviews_count",
            "opening_hours",
        ),
        google_field_mask="",
    ),
    FieldTierSpec(
        key=FieldTier.ENTERPRISE_ATMOSPHERE,
        label="Enterprise + Atmosphere (Demo — $0.00) — adds summary & attributes",
        cost_per_1000_usd=0.0,
        free_monthly_requests=1_000_000,
        fields=(
            "name",
            "address_full",
            "city",
            "state",
            "country_code",
            "location",
            "primary_category",
            "business_status",
            "phone_e164",
            "phone_national",
            "website_url",
            "rating",
            "reviews_count",
            "opening_hours",
            "description",
            "attributes",
        ),
        google_field_mask="",
    ),
)

DEMO_CAPABILITIES = ProviderCapabilities(
    max_results_per_query=60,
    page_size=20,
    max_pages=3,
    supports_rectangle_restriction=True,
    supports_type_filter=True,
    field_tiers=DEMO_FIELD_TIERS,
)

_PREFIXES: tuple[str, ...] = (
    "Al-Noor",
    "Nile Valley",
    "Zayed Specialist",
    "Cairo Elite",
    "Delta Care",
    "Royal Lotus",
    "Heliopolis Prime",
    "Maadi Modern",
    "Zamalek Central",
    "Alexandria Horizon",
    "New Cairo Pioneer",
    "Sphinx Advanced",
    "Pharos Med",
    "Emerald Hub",
    "Palm Hills",
    "October Star",
)

_STREETS: tuple[str, ...] = (
    "Tahrir St",
    "El-Thawra St",
    "26th of July Corridor",
    "90th Street North",
    "Road 9",
    "Fouad St",
    "Brazil St",
    "Al-Batal Ahmed Abdel Aziz St",
    "El-Merghany St",
    "Waslet Dahshur Rd",
)

_DISTRICTS: tuple[tuple[str, str], ...] = (
    ("Sheikh Zayed City", "Giza Governorate"),
    ("New Cairo", "Cairo Governorate"),
    ("Maadi", "Cairo Governorate"),
    ("Heliopolis", "Cairo Governorate"),
    ("Zamalek", "Cairo Governorate"),
    ("6th of October City", "Giza Governorate"),
    ("Smouha", "Alexandria Governorate"),
    ("Dokki", "Giza Governorate"),
)


class DemoDiscoveryProvider:
    key: str = "demo"
    name: str = "MapLead Demo Provider (Synthetic)"
    kind: str = "discovery"
    capabilities: ProviderCapabilities = DEMO_CAPABILITIES
    policy: ProviderDataPolicy = DEMO_POLICY

    def is_configured(self) -> bool:
        return True

    def status_message(self) -> str | None:
        return "Synthetic demo mode active — zero external calls or cost"

    def estimate_cost(self, requests: int, tier: FieldTier) -> float:
        _ = (requests, tier)
        return 0.0

    def search_area(self, request: AreaSearchRequest) -> AsyncIterator[ProviderPage]:
        return self.search_cell(request)

    async def search_cell(self, request: AreaSearchRequest) -> AsyncIterator[ProviderPage]:
        seed_input = (
            f"{request.bbox.south:.4f}:{request.bbox.west:.4f}:"
            f"{request.bbox.north:.4f}:{request.bbox.east:.4f}:{request.text_query}:{request.included_type}"
        )
        seed_int = int(hashlib.sha256(seed_input.encode("utf-8")).hexdigest()[:12], 16)
        rng = random.Random(seed_int)

        count = rng.randint(4, 10)
        businesses: list[NormalizedBusiness] = []
        now = datetime.now(UTC)

        cat_key = (
            request.included_type or request.text_query.split()[0].lower() if request.text_query else "clinic"
        )
        cat_spec = get_category(cat_key)
        category_label = cat_spec.label if cat_spec else (request.text_query.title() or "Medical Clinic")

        for idx in range(count):
            lat = rng.uniform(request.bbox.south, request.bbox.north)
            lng = rng.uniform(request.bbox.west, request.bbox.east)
            ext_hash = hashlib.sha256(f"{seed_input}:{idx}".encode()).hexdigest()[:12]
            external_id = f"demo_place_{ext_hash}"

            prefix = _PREFIXES[(seed_int + idx) % len(_PREFIXES)]
            street = _STREETS[(seed_int + idx * 3) % len(_STREETS)]
            building_no = 10 + ((seed_int + idx * 17) % 180)
            city, state = _DISTRICTS[(seed_int + idx * 2) % len(_DISTRICTS)]

            name = f"[DEMO] {prefix} {category_label.split('&')[0].strip()} #{idx + 1}"
            address_full = f"{building_no} {street}, {city}, {state}, Egypt"

            is_ent = request.field_tier in {FieldTier.ENTERPRISE, FieldTier.ENTERPRISE_ATMOSPHERE}
            is_atm = request.field_tier == FieldTier.ENTERPRISE_ATMOSPHERE

            has_phone = is_ent and (idx % 7 != 6)
            # Deliberately leave ~35% without a website so "Leads without websites" filter is well-populated
            has_website = is_ent and (idx % 3 != 1)

            phone_suffix = f"{10000000 + ((seed_int + idx * 97) % 89999999):08d}"
            phone_e164 = f"+2010{phone_suffix}" if has_phone else None
            phone_national = f"010 {phone_suffix[:4]} {phone_suffix[4:]}" if has_phone else None

            slug = normalize_business_name(prefix).replace(" ", "-")
            raw_web = f"https://{slug}-{ext_hash[:4]}.demo-clinic.eg" if has_website else None
            website_url, website_domain = normalize_url(raw_web)

            rating = round(rng.uniform(3.8, 4.9), 1) if is_ent else None
            reviews_count = rng.randint(12, 420) if is_ent else None
            opening_hours = (
                {
                    "weekday_descriptions": [
                        "Saturday: 10:00 AM – 10:00 PM",
                        "Sunday: 10:00 AM – 10:00 PM",
                        "Monday: 10:00 AM – 10:00 PM",
                        "Tuesday: 10:00 AM – 10:00 PM",
                        "Wednesday: 10:00 AM – 10:00 PM",
                        "Thursday: 10:00 AM – 10:00 PM",
                        "Friday: Closed",
                    ]
                }
                if is_ent
                else None
            )
            description = (
                f"Synthetic demo record for {name} in {city}. Generated locally for workflow verification."
                if is_atm
                else None
            )

            biz = NormalizedBusiness(
                provider=self.key,
                external_id=external_id,
                name=name,
                name_normalized=normalize_business_name(name),
                primary_category=cat_spec.key if cat_spec else cat_key,
                categories=[cat_spec.key if cat_spec else cat_key, "establishment"],
                location=LatLng(lat=round(lat, 6), lng=round(lng, 6)),
                address_full=address_full,
                street=f"{building_no} {street}",
                city=city,
                state=state,
                country_code="EG",
                postal_code=f"{11511 + (idx * 100)}",
                description=description,
                google_maps_url=f"https://www.google.com/maps/search/?api=1&query={lat:.6f},{lng:.6f}",
                phone_e164=phone_e164,
                phone_national=phone_national,
                website_url=website_url,
                website_domain=website_domain,
                rating=rating,
                reviews_count=reviews_count,
                price_level=2 if is_ent else None,
                opening_hours=opening_hours,
                is_open_now=True if is_ent else None,
                business_status=BusinessStatus.OPERATIONAL,
                attributes={"wheelchair_accessible": True, "synthetic_demo": True} if is_atm else {},
                verification_status=BusinessVerificationStatus.UNVERIFIED,
            )
            businesses.append(
                finalize_normalized_business(
                    biz,
                    tier=request.field_tier,
                    policy=self.policy,
                    fetched_at=now,
                )
            )

        yield ProviderPage(
            businesses=businesses,
            next_page_token=None,
            raw_count=len(businesses),
            sku=f"demo_search_{request.field_tier}",
            latency_ms=4,
        )

    async def get_details(
        self,
        external_id: str,
        *,
        field_tier: FieldTier = FieldTier.ENTERPRISE,
        language_code: str = "en",
    ) -> NormalizedBusiness | None:
        now = datetime.now(UTC)
        biz = NormalizedBusiness(
            provider=self.key,
            external_id=external_id,
            name=f"[DEMO] Synthetic Business ({external_id})",
            name_normalized=normalize_business_name(f"demo synthetic business {external_id}"),
            primary_category="clinic",
            categories=["clinic"],
            location=LatLng(lat=30.0444, lng=31.2357),
            address_full="10 Tahrir St, Cairo Governorate, Egypt",
            city="Cairo",
            state="Cairo Governorate",
            country_code="EG",
            phone_e164="+201012345678" if field_tier != FieldTier.PRO else None,
            phone_national="010 1234 5678" if field_tier != FieldTier.PRO else None,
            website_url="https://demo-business.eg/" if field_tier != FieldTier.PRO else None,
            website_domain="demo-business.eg" if field_tier != FieldTier.PRO else None,
            rating=4.7 if field_tier != FieldTier.PRO else None,
            reviews_count=128 if field_tier != FieldTier.PRO else None,
        )
        return finalize_normalized_business(biz, tier=field_tier, policy=self.policy, fetched_at=now)
