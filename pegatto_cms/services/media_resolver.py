"""Schema-driven media ID collection, resolution, and scrubbing for pegatto_cms."""

import copy
from collections.abc import Callable
from typing import Any

from pegatto_cms.models import PegattoMedia
from pegatto_cms.schemas.base import iter_top_level_fields


def serialize_media_ref(media: PegattoMedia) -> dict[str, Any]:
    """Serialize a PegattoMedia instance into a snake_case PegattoMediaRef dict."""
    return {
        "id": media.id,
        "url": media.url,
        "alt": media.alt,
        "filename": media.filename,
        "mime_type": media.mime_type,
        "resource_type": media.resource_type,
        "filesize": media.filesize,
        "width": media.width,
        "height": media.height,
    }


def _format_media_ref_map(
    media_ids: set[int], lookup: dict[int, PegattoMedia]
) -> dict[str, dict[str, Any]]:
    return {
        str(media_id): serialize_media_ref(lookup[media_id])
        for media_id in sorted(media_ids)
        if lookup.get(media_id) is not None
    }


def build_media_ref_map_by_ids(media_ids: set[int]) -> dict[str, dict[str, Any]]:
    """Bulk-fetch PegattoMedia rows by ID and return `{str(m.id): PegattoMediaRef}`."""
    if not media_ids:
        return {}
    return _format_media_ref_map(media_ids, PegattoMedia.objects.in_bulk(media_ids))


def _walk_media_fields(
    fields: list[dict[str, Any]],
    mapping: dict[str, Any],
    on_media: Callable[[dict[str, Any], str, int], None],
) -> None:
    if not isinstance(mapping, dict):
        return
    for field in fields:
        name = field["name"]
        if name not in mapping:
            continue
        value = mapping[name]
        if value is None:
            continue

        ftype = field.get("type")
        if ftype == "media":
            if isinstance(value, int) and not isinstance(value, bool):
                on_media(mapping, name, value)
        elif ftype == "group":
            if isinstance(value, dict):
                _walk_media_fields(field.get("fields", []), value, on_media)
        elif ftype == "array":
            if isinstance(value, list):
                item_fields = field.get("fields", [])
                for item in value:
                    if isinstance(item, dict):
                        _walk_media_fields(item_fields, item, on_media)


def collect_media_ids(schema: dict[str, Any], content: dict[str, Any]) -> set[int]:
    """Return all integer PegattoMedia IDs referenced in `content` per `schema`."""
    if not isinstance(content, dict):
        return set()
    ids: set[int] = set()
    _walk_media_fields(
        iter_top_level_fields(schema),
        content,
        lambda _container, _key, media_id: ids.add(media_id),
    )
    return ids


def scrub_media_id_from_content(
    schema: dict[str, Any],
    content: dict[str, Any],
    target_media_id: int,
) -> tuple[dict[str, Any], bool]:
    """Return a deep copy of `content` with any field matching `target_media_id` set to None."""
    if not isinstance(content, dict):
        return {}, False
    updated = copy.deepcopy(content)
    if not isinstance(target_media_id, int) or isinstance(target_media_id, bool):
        return updated, False

    changed = False

    def _scrub(container: dict[str, Any], key: str, media_id: int) -> None:
        nonlocal changed
        if media_id == target_media_id:
            container[key] = None
            changed = True

    _walk_media_fields(iter_top_level_fields(schema), updated, _scrub)
    return updated, changed


def resolve_content_media_map(
    schema: dict[str, Any],
    content: dict[str, Any],
    *,
    media_by_id: dict[int, PegattoMedia] | None = None,
) -> dict[str, dict[str, Any]]:
    """Return `{str(id): PegattoMediaRef}` for media IDs referenced in `content`."""
    media_ids = collect_media_ids(schema, content)
    if not media_ids:
        return {}
    lookup = (
        PegattoMedia.objects.in_bulk(media_ids)
        if media_by_id is None
        else media_by_id
    )
    return _format_media_ref_map(media_ids, lookup)
