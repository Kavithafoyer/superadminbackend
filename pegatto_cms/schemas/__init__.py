"""Public schema registry for Pegatto CMS static pages and product overviews."""

from typing import Any

from pegatto_cms.schemas.base import validate_content
from pegatto_cms.schemas.pages import PAGE_SCHEMAS
from pegatto_cms.schemas.product_pages import PRODUCT_PAGE_SCHEMA


def get_page_schema(slug: str) -> dict[str, Any]:
    """Return the declarative schema for a canonical page slug or raise KeyError."""
    if slug not in PAGE_SCHEMAS:
        raise KeyError(f"Unknown page schema slug: {slug!r}")
    return PAGE_SCHEMAS[slug]


def get_all_schemas() -> dict[str, dict[str, Any]]:
    """Return all 6 global page schemas plus the shared product-page schema."""
    return {
        **PAGE_SCHEMAS,
        "product-page": PRODUCT_PAGE_SCHEMA,
    }


__all__ = [
    "PAGE_SCHEMAS",
    "PRODUCT_PAGE_SCHEMA",
    "get_all_schemas",
    "get_page_schema",
    "validate_content",
]
