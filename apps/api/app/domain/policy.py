"""Provider Data Policy engine governing field retention, TTL expiration, and exportability."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any

from app.domain.enums import FieldStateKind
from app.domain.models import NormalizedBusiness


class FieldGroup(StrEnum):
    IDENTIFIER = "identifier"
    GEO = "geo"
    CONTENT = "content"
    CONTACT = "contact"
    REPUTATION = "reputation"


class RetentionKind(StrEnum):
    INDEFINITE = "indefinite"
    TTL = "ttl"
    TRANSIENT = "transient"


@dataclass(frozen=True, slots=True)
class FieldGroupPolicy:
    group: FieldGroup
    retention: RetentionKind
    ttl_days: int | None
    exportable: bool


@dataclass(frozen=True, slots=True)
class ProviderDataPolicy:
    provider_key: str
    attribution: str
    summary: str
    field_groups: tuple[FieldGroupPolicy, ...]

    def policy_for_group(self, group: FieldGroup) -> FieldGroupPolicy:
        for item in self.field_groups:
            if item.group == group:
                return item
        for item in self.field_groups:
            if item.group == FieldGroup.CONTENT:
                return item
        raise KeyError(f"Field group '{group}' is not defined in policy for '{self.provider_key}'")

    def is_group_exportable(self, group: FieldGroup) -> bool:
        return self.policy_for_group(group).exportable

    def non_exportable_fields(self) -> set[str]:
        non_exp: set[str] = set()
        for field_name, grp in FIELD_TO_GROUP.items():
            if not self.is_group_exportable(grp):
                non_exp.add(field_name)
        return non_exp


FIELD_TO_GROUP: dict[str, FieldGroup] = {
    "external_id": FieldGroup.IDENTIFIER,
    "place_id": FieldGroup.IDENTIFIER,
    "lat": FieldGroup.GEO,
    "lng": FieldGroup.GEO,
    "latitude": FieldGroup.GEO,
    "longitude": FieldGroup.GEO,
    "coordinates": FieldGroup.GEO,
    "name": FieldGroup.CONTENT,
    "primary_category": FieldGroup.CONTENT,
    "categories": FieldGroup.CONTENT,
    "description": FieldGroup.CONTENT,
    "address_full": FieldGroup.CONTENT,
    "street": FieldGroup.CONTENT,
    "city": FieldGroup.CONTENT,
    "state": FieldGroup.CONTENT,
    "country_code": FieldGroup.CONTENT,
    "postal_code": FieldGroup.CONTENT,
    "google_maps_url": FieldGroup.CONTENT,
    "opening_hours": FieldGroup.CONTENT,
    "current_open_now": FieldGroup.CONTENT,
    "current_open_status": FieldGroup.CONTENT,
    "business_status": FieldGroup.CONTENT,
    "attributes": FieldGroup.CONTENT,
    "phone": FieldGroup.CONTACT,
    "phone_e164": FieldGroup.CONTACT,
    "phone_national": FieldGroup.CONTACT,
    "website": FieldGroup.CONTACT,
    "website_url": FieldGroup.CONTACT,
    "website_domain": FieldGroup.CONTACT,
    "email": FieldGroup.CONTACT,
    "primary_email": FieldGroup.CONTACT,
    "social_links": FieldGroup.CONTACT,
    "rating": FieldGroup.REPUTATION,
    "reviews_count": FieldGroup.REPUTATION,
    "price_level": FieldGroup.REPUTATION,
}

USER_OWNED_CRM_FIELDS: frozenset[str] = frozenset(
    {
        "id",
        "lead_id",
        "business_id",
        "status",
        "lead_status",
        "priority",
        "assignee_id",
        "assignee_name",
        "follow_up_at",
        "last_contacted_at",
        "tags",
        "notes",
        "notes_count",
        "latest_note",
        "completeness_score",
        "verification_status",
        "provider",
        "source_provider",
        "discovered_at",
        "project_id",
        "project_name",
    }
)

GOOGLE_PLACES_POLICY = ProviderDataPolicy(
    provider_key="google_places",
    attribution="Google Maps",
    summary=(
        "Only the Place ID may be stored indefinitely. Coordinates may be cached for up to 30 days. "
        "Other content is display-only, refreshed on demand, and excluded from exports."
    ),
    field_groups=(
        FieldGroupPolicy(FieldGroup.IDENTIFIER, RetentionKind.INDEFINITE, None, True),
        FieldGroupPolicy(FieldGroup.GEO, RetentionKind.TTL, 30, False),
        FieldGroupPolicy(FieldGroup.CONTENT, RetentionKind.TRANSIENT, None, False),
        FieldGroupPolicy(FieldGroup.CONTACT, RetentionKind.TRANSIENT, None, False),
        FieldGroupPolicy(FieldGroup.REPUTATION, RetentionKind.TRANSIENT, None, False),
    ),
)

OVERTURE_POLICY = ProviderDataPolicy(
    provider_key="overture",
    attribution="© Overture Maps Foundation / OpenStreetMap contributors",
    summary="Licensed under CDLA-Permissive-2.0 / ODbL. Storable and exportable with attribution.",
    field_groups=(
        FieldGroupPolicy(FieldGroup.IDENTIFIER, RetentionKind.INDEFINITE, None, True),
        FieldGroupPolicy(FieldGroup.GEO, RetentionKind.INDEFINITE, None, True),
        FieldGroupPolicy(FieldGroup.CONTENT, RetentionKind.INDEFINITE, None, True),
        FieldGroupPolicy(FieldGroup.CONTACT, RetentionKind.INDEFINITE, None, True),
        FieldGroupPolicy(FieldGroup.REPUTATION, RetentionKind.INDEFINITE, None, True),
    ),
)

OPEN_PLACES_POLICY = OVERTURE_POLICY

DEMO_POLICY = ProviderDataPolicy(
    provider_key="demo",
    attribution="MapLead Synthetic Demo Dataset",
    summary="Synthetic data generated locally in APP_MODE=demo. Freely storable and exportable for evaluation.",
    field_groups=(
        FieldGroupPolicy(FieldGroup.IDENTIFIER, RetentionKind.INDEFINITE, None, True),
        FieldGroupPolicy(FieldGroup.GEO, RetentionKind.INDEFINITE, None, True),
        FieldGroupPolicy(FieldGroup.CONTENT, RetentionKind.INDEFINITE, None, True),
        FieldGroupPolicy(FieldGroup.CONTACT, RetentionKind.INDEFINITE, None, True),
        FieldGroupPolicy(FieldGroup.REPUTATION, RetentionKind.INDEFINITE, None, True),
    ),
)

DEMO_PROVIDER_POLICY = DEMO_POLICY

POLICIES_BY_PROVIDER: dict[str, ProviderDataPolicy] = {
    "google_places": GOOGLE_PLACES_POLICY,
    "overture": OVERTURE_POLICY,
    "open_places": OPEN_PLACES_POLICY,
    "demo": DEMO_POLICY,
}


def get_provider_policy(provider_key: str) -> ProviderDataPolicy:
    return POLICIES_BY_PROVIDER.get(provider_key, GOOGLE_PLACES_POLICY)


def compute_expiry_timestamps(
    policy: ProviderDataPolicy,
    fetched_at: datetime | None = None,
) -> tuple[datetime | None, datetime | None]:
    """Return ``(content_expires_at, geo_expires_at)`` for a record fetched at ``fetched_at``."""
    now = fetched_at or datetime.now(UTC)
    cp = policy.policy_for_group(FieldGroup.CONTENT)
    gp = policy.policy_for_group(FieldGroup.GEO)

    content_exp: datetime | None = None
    if cp.retention == RetentionKind.TRANSIENT:
        content_exp = now
    elif cp.retention == RetentionKind.TTL and cp.ttl_days is not None:
        content_exp = now + timedelta(days=cp.ttl_days)

    geo_exp: datetime | None = None
    if gp.retention == RetentionKind.TRANSIENT:
        geo_exp = now
    elif gp.retention == RetentionKind.TTL and gp.ttl_days is not None:
        geo_exp = now + timedelta(days=gp.ttl_days)

    return content_exp, geo_exp


def apply_policy_to_business(
    biz: NormalizedBusiness,
    policy: ProviderDataPolicy,
    *,
    now: datetime | None = None,
) -> NormalizedBusiness:
    ts = now or biz.fetched_at or datetime.now(UTC)
    content_exp, geo_exp = compute_expiry_timestamps(policy, ts)
    biz.content_expires_at = content_exp
    biz.geo_expires_at = geo_exp
    biz.attribution = policy.attribution
    return biz


def exportable_fields_for_policy(policy: ProviderDataPolicy) -> set[str]:
    allowed = set(USER_OWNED_CRM_FIELDS)
    for field_name, grp in FIELD_TO_GROUP.items():
        if policy.is_group_exportable(grp):
            allowed.add(field_name)
    return allowed


def filter_exportable_fields(
    row: dict[str, Any],
    policy: ProviderDataPolicy,
) -> tuple[dict[str, Any], list[str]]:
    """Return ``(filtered_row_with_disallowed_keys_removed, removed_field_names)``."""
    allowed = exportable_fields_for_policy(policy)
    filtered: dict[str, Any] = {}
    removed: list[str] = []
    for k, v in row.items():
        if k in allowed:
            filtered[k] = v
        else:
            removed.append(k)
    return filtered, removed


def redact_record_for_export(
    row: dict[str, Any],
    policy: ProviderDataPolicy,
) -> tuple[dict[str, Any], list[str]]:
    """Return ``(row_with_disallowed_values_set_to_None, excluded_field_names)``."""
    allowed = exportable_fields_for_policy(policy)
    redacted: dict[str, Any] = {}
    excluded: list[str] = []
    for k, v in row.items():
        if k in allowed:
            redacted[k] = v
        else:
            redacted[k] = None
            excluded.append(k)
    return redacted, excluded


def purge_expired_fields(
    biz: NormalizedBusiness,
    policy: ProviderDataPolicy | None = None,
    *,
    now: datetime | None = None,
) -> list[str]:
    """Null out expired content/geo fields on ``biz`` in place and mark their provenance ``RESTRICTED``."""
    current = now or datetime.now(UTC)
    purged: list[str] = []

    if biz.content_expires_at is not None and current >= biz.content_expires_at:
        for attr in (
            "phone_e164",
            "phone_national",
            "website_url",
            "website_domain",
            "address_full",
            "street",
            "city",
            "state",
            "postal_code",
            "description",
            "rating",
            "reviews_count",
            "price_level",
            "opening_hours",
        ):
            if getattr(biz, attr, None) is not None:
                setattr(biz, attr, None)
                purged.append(attr)
        for fk, prov in list(biz.field_status.items()):
            grp = FIELD_TO_GROUP.get(fk, FieldGroup.CONTENT)
            if grp in {FieldGroup.CONTENT, FieldGroup.CONTACT, FieldGroup.REPUTATION}:
                biz.field_status[fk] = replace(prov, state=FieldStateKind.RESTRICTED)

    if biz.geo_expires_at is not None and current >= biz.geo_expires_at:
        if biz.latitude is not None or biz.longitude is not None or biz.location is not None:
            biz.latitude = None
            biz.longitude = None
            biz.location = None
            purged.extend(["latitude", "longitude"])
        if "coordinates" in biz.field_status:
            biz.field_status["coordinates"] = replace(
                biz.field_status["coordinates"],
                state=FieldStateKind.RESTRICTED,
            )

    return purged


def purge_expired_content(
    biz: NormalizedBusiness,
    *,
    now: datetime | None = None,
) -> NormalizedBusiness:
    purge_expired_fields(biz, get_provider_policy(biz.provider), now=now)
    return biz
