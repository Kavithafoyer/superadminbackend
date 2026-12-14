"""IndexNow URL builders and non-blocking submission client."""

import logging
import os

import requests

logger = logging.getLogger(__name__)

DEFAULT_SITE_URL = "https://pegatto.in"
INDEXNOW_ENDPOINT = "https://api.indexnow.org/indexnow"


def _get_site_url() -> str:
    return (os.getenv("PEGATTO_SITE_URL") or "").strip().rstrip("/") or DEFAULT_SITE_URL


def build_post_url(slug: str) -> str:
    """Build canonical public URL for a Pegatto blog post."""
    clean_slug = (slug or "").strip().lstrip("/")
    return f"{_get_site_url()}/blog/{clean_slug}"


def build_landing_page_url(industry: str, slug: str) -> str:
    """Build canonical public URL for a Pegatto industry or product landing page."""
    clean_industry = (industry or "").strip().strip("/")
    clean_slug = (slug or "").strip().lstrip("/")
    if clean_industry == "pegatto-people":
        return f"{_get_site_url()}/products/pegatto-people/{clean_slug}"
    return f"{_get_site_url()}/industries/{clean_industry}/{clean_slug}"


def ping_indexnow(url: str) -> dict:
    """Ping IndexNow for a newly published URL without raising on failure."""
    api_key = (os.getenv("PEGATTO_INDEXNOW_API_KEY") or "").strip()
    if not api_key or not (url or "").strip():
        return {"pinged": False, "url": url, "error": None}

    try:
        response = requests.get(
            INDEXNOW_ENDPOINT,
            params={"url": url, "key": api_key},
            timeout=3,
        )
    except Exception as exc:
        logger.warning("IndexNow ping failed for %s: %s", url, exc)
        return {"pinged": False, "url": url, "error": str(exc)}

    if not (200 <= response.status_code < 300):
        error_msg = f"HTTP {response.status_code}: {(response.text or '')[:200]}"
        logger.warning("IndexNow returned non-2xx for %s: %s", url, error_msg)
        return {"pinged": False, "url": url, "error": error_msg}

    return {"pinged": True, "url": url, "error": None}
