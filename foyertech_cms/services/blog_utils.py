"""Slug, HTML text extraction, read-time, and media scrubbing helpers for blog content."""

import html
import re
import unicodedata
from urllib.parse import unquote

_SCRIPT_STYLE_RE = re.compile(
    r"<(script|style)\b[^>]*>.*?</\1>",
    flags=re.IGNORECASE | re.DOTALL,
)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_IMG_TAG_RE = re.compile(r"<img\b[^>]*>", flags=re.IGNORECASE)
_IMG_SRC_RE = re.compile(
    r"""\bsrc\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""",
    flags=re.IGNORECASE,
)


def format_slug(text: str) -> str:
    """Normalize arbitrary text into a lowercase ASCII hyphenated slug."""
    ascii_text = (
        unicodedata.normalize("NFKD", str(text or ""))
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def assign_unique_slug(
    model_cls,
    base_text: str,
    instance=None,
    max_length: int = 160,
    fallback: str = "item",
) -> str:
    """Generate a unique slug for model_cls, appending -2, -3... on collision."""
    safe_max = max(1, int(max_length))
    fallback_slug = format_slug(fallback) or "item"
    base_slug = format_slug(base_text) or fallback_slug
    base_slug = base_slug[:safe_max].strip("-") or fallback_slug[:safe_max]

    qs = model_cls.objects.all()
    if instance is not None and getattr(instance, "pk", None) is not None:
        qs = qs.exclude(pk=instance.pk)

    if not qs.filter(slug=base_slug).exists():
        return base_slug

    counter = 2
    while True:
        suffix = f"-{counter}"
        prefix_limit = max(1, safe_max - len(suffix))
        prefix = base_slug[:prefix_limit].rstrip("-") or fallback_slug[:prefix_limit]
        candidate = f"{prefix}{suffix}"
        if not qs.filter(slug=candidate).exists():
            return candidate
        counter += 1


def strip_html_to_text(raw_html: str) -> str:
    """Strip HTML tags/scripts/styles and decode entities into normalized plain text."""
    if not raw_html:
        return ""
    cleaned = _SCRIPT_STYLE_RE.sub(" ", str(raw_html))
    cleaned = _HTML_TAG_RE.sub(" ", cleaned)
    cleaned = html.unescape(cleaned)
    return " ".join(cleaned.split())


def compute_word_count_and_read_time(content_html: str) -> tuple[int, str]:
    """Compute plain-text word count and human-readable reading time."""
    plain = strip_html_to_text(content_html)
    word_count = len(plain.split()) if plain else 0
    minutes = max(1, round(word_count / 200))
    return word_count, f"{minutes} min read"


def _src_matches_media(src_value: str, target_url: str, target_key: str) -> bool:
    raw_src = unquote(html.unescape((src_value or "").strip()))
    if not raw_src:
        return False
    src_no_query = raw_src.split("#", 1)[0].split("?", 1)[0].rstrip("/")
    if target_url:
        norm_url = unquote(target_url).split("#", 1)[0].split("?", 1)[0].rstrip("/")
        if raw_src == target_url or (norm_url and src_no_query == norm_url):
            return True
    if target_key:
        norm_key = unquote(target_key).lstrip("/")
        if norm_key and re.search(
            r"(?:^|/)" + re.escape(norm_key) + r"$",
            src_no_query,
        ):
            return True
    return False


def scrub_media_img_tags(
    content_html: str, *, media_url: str = "", r2_key: str = ""
) -> tuple[str, bool]:
    """Remove <img> tags referencing media_url or r2_key while preserving other content."""
    if not content_html:
        return "", False
    target_url = (media_url or "").strip()
    target_key = (r2_key or "").strip()
    if not target_url and not target_key:
        return content_html, False

    changed = False

    def _replace_img(match: re.Match) -> str:
        nonlocal changed
        tag = match.group(0)
        src_match = _IMG_SRC_RE.search(tag)
        if not src_match:
            return tag
        src_val = next((g for g in src_match.groups() if g is not None), "")
        if _src_matches_media(src_val, target_url, target_key):
            changed = True
            return ""
        return tag

    scrubbed = _IMG_TAG_RE.sub(_replace_img, content_html)
    return scrubbed, changed
