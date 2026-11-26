"""Business data normalization, provenance assignment, and completeness scoring."""

from __future__ import annotations

import re
import unicodedata
from datetime import UTC, datetime
from urllib.parse import urlparse

import phonenumbers
from phonenumbers import NumberParseException, PhoneNumberFormat

from app.domain.enums import FieldStateKind, FieldTier
from app.domain.models import FieldProvenance, NormalizedBusiness, NormalizedContact
from app.domain.policy import ProviderDataPolicy, apply_policy_to_business

_ARABIC_TATWEEL = "\u0640"
_ARABIC_CHAR_MAP = str.maketrans(
    {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ة": "ه",
        "ى": "ي",
    }
)
_NON_WORD_RE = re.compile(r"[^\w\s]", re.UNICODE)
_MULTISPACE_RE = re.compile(r"\s+")


def normalize_business_name(name: str | None) -> str:
    """Normalize a business name (Arabic & Latin) for deterministic and trigram deduplication."""
    if not name:
        return ""
    text = name.replace(_ARABIC_TATWEEL, "").translate(_ARABIC_CHAR_MAP)
    decomposed = unicodedata.normalize("NFKD", text)
    without_marks = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    cleaned = _NON_WORD_RE.sub(" ", without_marks).casefold()
    return _MULTISPACE_RE.sub(" ", cleaned).strip()


def normalize_phone(
    raw_phone: str | None,
    default_region: str = "EG",
) -> tuple[str | None, str | None]:
    """Parse a phone string and return ``(e164, national)`` or ``(None, None)`` if invalid."""
    if not raw_phone or not raw_phone.strip():
        return None, None
    cleaned = raw_phone.strip()
    try:
        parsed = phonenumbers.parse(cleaned, default_region)
        if not phonenumbers.is_valid_number(parsed):
            return None, None
        e164 = phonenumbers.format_number(parsed, PhoneNumberFormat.E164)
        national = phonenumbers.format_number(parsed, PhoneNumberFormat.NATIONAL)
        return e164, national
    except NumberParseException:
        return None, None


def normalize_phone_e164(raw_phone: str | None, default_region: str = "EG") -> str | None:
    e164, _ = normalize_phone(raw_phone, default_region=default_region)
    return e164


def normalize_url(raw_url: str | None) -> tuple[str | None, str | None]:
    """Normalize an HTTP(S) URL and extract its lowercase domain (without ``www.``)."""
    if not raw_url or not raw_url.strip():
        return None, None
    candidate = raw_url.strip()
    if ":" in candidate.split("/")[0] and not candidate.lower().startswith(("http://", "https://")):
        return None, None
    if "://" not in candidate:
        candidate = f"https://{candidate}"
    try:
        parsed = urlparse(candidate)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            return None, None
        host = parsed.hostname.lower().strip(".")
        if "." not in host:
            return None, None
        domain = host[4:] if host.startswith("www.") else host
        path = parsed.path or ""
        query = f"?{parsed.query}" if parsed.query else ""
        normalized = f"{parsed.scheme.lower()}://{host}{path}{query}"
        return normalized, domain
    except ValueError:
        return None, None


def normalize_website_url(raw_url: str | None) -> tuple[str | None, str | None]:
    return normalize_url(raw_url)


def compute_completeness_score(
    business: NormalizedBusiness | None = None,
    *,
    has_name: bool = False,
    has_category: bool = False,
    has_address: bool = False,
    has_coordinates: bool = False,
    has_phone: bool = False,
    has_website: bool = False,
    has_email: bool = False,
    has_social: bool = False,
    has_rating: bool = False,
    has_reviews: bool = False,
    has_hours: bool = False,
) -> int:
    """Compute a 0–100 completeness score from either a ``NormalizedBusiness`` or keyword flags."""
    if business is not None:
        has_name = bool(business.name and business.name.strip())
        has_category = bool(business.primary_category)
        has_address = bool(business.address_full)
        has_coordinates = business.latitude is not None and business.longitude is not None
        has_phone = bool(business.phone_e164 or business.phone_national)
        has_website = bool(business.website_url)
        has_email = any(c.contact_type == "email" and c.value for c in business.contacts)
        has_social = any(
            c.contact_type in {"facebook", "instagram", "linkedin", "x", "whatsapp"}
            for c in business.contacts
        )
        has_rating = business.rating is not None
        has_reviews = business.reviews_count is not None
        has_hours = bool(business.opening_hours)

    score = 0
    if has_name:
        score += 12
    if has_category:
        score += 8
    if has_address:
        score += 12
    if has_coordinates:
        score += 10
    if has_phone:
        score += 18
    if has_website:
        score += 14
    if has_email:
        score += 8
    if has_social:
        score += 6
    if has_rating:
        score += 5
    if has_reviews:
        score += 3
    if has_hours:
        score += 4
    return min(100, score)


def finalize_normalized_business(
    biz: NormalizedBusiness,
    *,
    tier: FieldTier,
    policy: ProviderDataPolicy,
    fetched_at: datetime | None = None,
) -> NormalizedBusiness:
    """Populate field provenance (`available` vs `unavailable` vs `not_investigated`), expiry, and score."""
    ts = fetched_at or datetime.now(UTC)
    biz.fetched_at = ts
    apply_policy_to_business(biz, policy, now=ts)

    is_ent = tier in {FieldTier.ENTERPRISE, FieldTier.ENTERPRISE_ATMOSPHERE}
    is_atm = tier == FieldTier.ENTERPRISE_ATMOSPHERE

    def _prov(present: bool, investigated: bool, expires: datetime | None) -> FieldProvenance:
        if not investigated:
            return FieldProvenance(state=FieldStateKind.NOT_INVESTIGATED, source=None, checked_at=None)
        return FieldProvenance(
            state=FieldStateKind.AVAILABLE if present else FieldStateKind.UNAVAILABLE,
            source=biz.provider,
            checked_at=ts,
            expires_at=expires,
            verification_status=str(biz.verification_status),
        )

    c_exp = biz.content_expires_at
    g_exp = biz.geo_expires_at

    biz.field_status = {
        "name": _prov(bool(biz.name), True, c_exp),
        "primary_category": _prov(bool(biz.primary_category), True, c_exp),
        "address_full": _prov(bool(biz.address_full), True, c_exp),
        "coordinates": _prov(biz.latitude is not None and biz.longitude is not None, True, g_exp),
        "phone": _prov(bool(biz.phone_e164 or biz.phone_national), is_ent, c_exp),
        "website": _prov(bool(biz.website_url), is_ent, c_exp),
        "rating": _prov(biz.rating is not None, is_ent, c_exp),
        "reviews_count": _prov(biz.reviews_count is not None, is_ent, c_exp),
        "opening_hours": _prov(bool(biz.opening_hours), is_ent, c_exp),
        "description": _prov(bool(biz.description), is_atm, c_exp),
        # Email and social media are never returned by Google Places / POI discovery directly
        "email": FieldProvenance(state=FieldStateKind.NOT_INVESTIGATED, source=None, checked_at=None),
        "social_links": FieldProvenance(state=FieldStateKind.NOT_INVESTIGATED, source=None, checked_at=None),
    }

    if biz.phone_e164:
        biz.contacts.append(
            NormalizedContact(
                contact_type="phone",
                value=biz.phone_national or biz.phone_e164,
                normalized_value=biz.phone_e164,
                source=biz.provider,
                discovered_at=ts,
                verification_status="provider_reported",
                confidence=0.95,
                is_primary=True,
            )
        )
    if biz.website_url and biz.website_domain:
        biz.contacts.append(
            NormalizedContact(
                contact_type="website",
                value=biz.website_url,
                normalized_value=biz.website_domain,
                source=biz.provider,
                discovered_at=ts,
                verification_status="provider_reported",
                confidence=0.95,
                is_primary=True,
            )
        )

    biz.completeness_score = compute_completeness_score(biz)
    return biz


__all__ = [
    "FieldProvenance",
    "NormalizedBusiness",
    "NormalizedContact",
    "compute_completeness_score",
    "finalize_normalized_business",
    "normalize_business_name",
    "normalize_phone",
    "normalize_phone_e164",
    "normalize_url",
    "normalize_website_url",
]
