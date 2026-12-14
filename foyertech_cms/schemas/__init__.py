"""Public schema registry for Foyertech CMS pages and collections."""

from typing import Any

from foyertech_cms.schemas.base import validate_content
from foyertech_cms.schemas.collections import INDUSTRY_SCHEMA, SERVICE_SCHEMA
from foyertech_cms.schemas.pages import PAGE_SCHEMAS


def get_page_schema(slug: str) -> dict[str, Any]:
    """Return the declarative schema for a canonical page slug or raise KeyError."""
    if slug not in PAGE_SCHEMAS:
        raise KeyError(f"Unknown page schema slug: {slug!r}")
    return PAGE_SCHEMAS[slug]


def get_all_schemas() -> dict[str, Any]:
    """Return all registered page, service, and industry schemas."""
    return {
        "pages": dict(PAGE_SCHEMAS),
        "service": SERVICE_SCHEMA,
        "industry": INDUSTRY_SCHEMA,
    }


__all__ = [
    "INDUSTRY_SCHEMA",
    "PAGE_SCHEMAS",
    "SERVICE_SCHEMA",
    "get_all_schemas",
    "get_page_schema",
    "validate_content",
]
