"""Business category taxonomy and search query builder."""

from __future__ import annotations

from app.providers.categories import (
    CATEGORIES,
    CATEGORIES_BY_KEY,
    CATEGORY_GROUPS,
    CategorySpec,
)
from app.providers.categories import (
    get_category as _get_category,
)


def get_category(key: str | None) -> CategorySpec | None:
    if not key:
        return None
    return _get_category(key)


def build_text_query(category_key: str | None, custom_keywords: str | None) -> str:
    """Combine a category key and optional user keywords into a search query string."""
    parts: list[str] = []
    if custom_keywords and custom_keywords.strip():
        parts.append(custom_keywords.strip())
    cat = get_category(category_key)
    if cat is not None:
        primary_kw = cat.keywords[0]
        if not parts or primary_kw.lower() not in parts[0].lower():
            parts.append(primary_kw)
    return " ".join(parts).strip()


__all__ = [
    "CATEGORIES",
    "CATEGORIES_BY_KEY",
    "CATEGORY_GROUPS",
    "CategorySpec",
    "build_text_query",
    "get_category",
]
