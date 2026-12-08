"""Next.js ISR cache tag revalidation client."""

import logging
import os

import requests

logger = logging.getLogger(__name__)


def trigger_revalidation(tags: list[str]) -> dict:
    """POST deduplicated cache tags to Next.js revalidation endpoint without raising."""
    deduped = list(dict.fromkeys(tag for tag in tags if tag))
    url = (os.getenv("FOYERTECH_REVALIDATE_URL") or "").strip()
    if not url or not deduped:
        return {"triggered": False, "tags": deduped, "error": None}

    secret = (os.getenv("FOYERTECH_REVALIDATE_SECRET") or "").strip()
    headers = {"X-Revalidate-Secret": secret}

    try:
        response = requests.post(
            url,
            json={"tags": deduped},
            headers=headers,
            timeout=5,
        )
    except requests.RequestException as exc:
        logger.warning("Foyertech revalidation request failed: %s", exc)
        return {"triggered": False, "tags": deduped, "error": str(exc)}

    if not (200 <= response.status_code < 300):
        error_msg = f"HTTP {response.status_code}: {response.text[:200]}"
        logger.warning("Foyertech revalidation returned non-2xx: %s", error_msg)
        return {"triggered": False, "tags": deduped, "error": error_msg}

    return {"triggered": True, "tags": deduped, "error": None}
