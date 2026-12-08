"""Media ID collection, inline expansion, and reverse-reference lookup."""

import copy
from typing import Any

from foyertech_cms.models import (
    FoyertechIndustry,
    FoyertechMedia,
    FoyertechPage,
    FoyertechService,
)
from foyertech_cms.schemas import INDUSTRY_SCHEMA, SERVICE_SCHEMA, get_page_schema
from foyertech_cms.schemas.base import iter_top_level_fields


def _collect_from_field(field: dict[str, Any], value: Any, out: set[int]) -> None:
    if value is None:
        return
    ftype = field["type"]
    if ftype == "media":
        if isinstance(value, int) and not isinstance(value, bool):
            out.add(value)
        return
    if ftype == "group" and isinstance(value, dict):
        for child in field.get("fields", []):
            child_name = child["name"]
            if child_name in value:
                _collect_from_field(child, value[child_name], out)
        return
    if ftype == "array" and isinstance(value, list):
        for item in value:
            if not isinstance(item, dict):
                continue
            for child in field.get("fields", []):
                child_name = child["name"]
                if child_name in item:
                    _collect_from_field(child, item[child_name], out)


def collect_media_ids(schema: dict[str, Any], content: dict[str, Any]) -> set[int]:
    """Return all integer media IDs referenced in `content` according to `schema`."""
    if not isinstance(content, dict):
        return set()
    ids: set[int] = set()
    for section in iter_top_level_fields(schema):
        section_name = section["name"]
        if section_name in content:
            _collect_from_field(section, content[section_name], ids)
    return ids


def serialize_media_ref(media: FoyertechMedia) -> dict[str, Any]:
    """Serialize a FoyertechMedia instance into the canonical camelCase reference."""
    return {
        "id": media.id,
        "url": media.url,
        "alt": media.alt,
        "filename": media.filename,
        "mimeType": media.mime_type,
        "filesize": media.filesize,
        "width": media.width,
        "height": media.height,
    }


def build_resolved_media_map(media_ids: set[int]) -> dict[str, dict[str, Any]]:
    """Fetch media records in bulk and return `{str(media.id): serialized_dict}`."""
    if not media_ids:
        return {}
    queryset = FoyertechMedia.objects.filter(id__in=media_ids)
    return {str(media.id): serialize_media_ref(media) for media in queryset}


def _expand_in_place(
    field: dict[str, Any],
    container: dict[str, Any],
    key: str,
    resolved_map: dict[str, dict[str, Any]],
) -> None:
    if key not in container:
        return
    value = container[key]
    if value is None:
        return

    ftype = field["type"]
    if ftype == "media":
        if isinstance(value, int) and not isinstance(value, bool):
            ref = resolved_map.get(str(value))
            container[key] = copy.deepcopy(ref) if ref is not None else None
        return

    if ftype == "group" and isinstance(value, dict):
        for child in field.get("fields", []):
            _expand_in_place(child, value, child["name"], resolved_map)
        return

    if ftype == "array" and isinstance(value, list):
        for item in value:
            if not isinstance(item, dict):
                continue
            for child in field.get("fields", []):
                _expand_in_place(child, item, child["name"], resolved_map)


def expand_content_media(
    schema: dict[str, Any], content: dict[str, Any]
) -> dict[str, Any]:
    """Return a deep copy of `content` with media IDs expanded inline (or None if missing)."""
    if not isinstance(content, dict):
        return {}
    expanded = copy.deepcopy(content)
    media_ids = collect_media_ids(schema, expanded)
    resolved_map = build_resolved_media_map(media_ids)

    for section in iter_top_level_fields(schema):
        _expand_in_place(section, expanded, section["name"], resolved_map)
    return expanded


def find_referencing_documents(media_id: int) -> list[dict[str, Any]]:
    """Find all pages, services, and industries referencing `media_id` and their cache tags."""
    results: list[dict[str, Any]] = []

    for page in FoyertechPage.objects.all().only("slug", "content"):
        try:
            schema = get_page_schema(page.slug)
        except KeyError:
            continue
        if media_id in collect_media_ids(schema, page.content or {}):
            tags = [f"global:{page.slug}"]
            if page.slug == "about-page":
                tags.append("global:careers-page")
            results.append({"type": "page", "slug": page.slug, "tags": tags})

    for service in FoyertechService.objects.all().only("slug", "content"):
        if media_id in collect_media_ids(SERVICE_SCHEMA, service.content or {}):
            results.append(
                {
                    "type": "service",
                    "slug": service.slug,
                    "tags": [
                        "collection:services",
                        f"collection:services:{service.slug}",
                    ],
                }
            )

    for industry in FoyertechIndustry.objects.all().only("slug", "content"):
        if media_id in collect_media_ids(INDUSTRY_SCHEMA, industry.content or {}):
            results.append(
                {
                    "type": "industry",
                    "slug": industry.slug,
                    "tags": [
                        "collection:industries",
                        f"collection:industries:{industry.slug}",
                    ],
                }
            )

    return results
