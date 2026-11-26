"""Shared domain enumerations.

These are plain ``StrEnum`` values so they can be used by pure domain code, Pydantic schemas and
SQLAlchemy models (which map them onto native PostgreSQL enums) without import cycles.
"""

from __future__ import annotations

from enum import StrEnum


class FieldTier(StrEnum):
    """Provider field tier. Determines which fields are requested and therefore the billed SKU."""

    PRO = "pro"
    ENTERPRISE = "enterprise"
    ENTERPRISE_ATMOSPHERE = "enterprise_atmosphere"


class BusinessStatus(StrEnum):
    OPERATIONAL = "operational"
    CLOSED_TEMPORARILY = "closed_temporarily"
    CLOSED_PERMANENTLY = "closed_permanently"
    UNKNOWN = "unknown"


class BusinessVerificationStatus(StrEnum):
    UNVERIFIED = "unverified"
    PROVIDER_REPORTED = "provider_reported"
    VERIFIED = "verified"
    INVALID = "invalid"


class FieldStateKind(StrEnum):
    """State of a single logical field of a business record.

    * ``available`` — the source was asked and returned a value.
    * ``unavailable`` — the source was asked and has no value (e.g. no website listed).
    * ``not_investigated`` — nobody asked yet (e.g. phone not requested at the Pro tier).
    * ``restricted`` — a value existed but was removed by the provider data policy (expired).
    * ``error`` — the lookup failed; the true state is unknown.
    """

    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    NOT_INVESTIGATED = "not_investigated"
    RESTRICTED = "restricted"
    ERROR = "error"
