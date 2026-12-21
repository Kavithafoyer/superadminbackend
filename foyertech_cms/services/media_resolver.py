"""Media ID collection, inline expansion, and reverse-reference lookup."""

import copy
from typing import Any

from django.db.models import Q
from django.utils import timezone

from foyertech_cms.models import (
    FoyertechBlogAuthor,
    FoyertechBlogPost,
    FoyertechIndustry,
    FoyertechMedia,
    FoyertechPage,
    FoyertechService,
)
from foyertech_cms.schemas import INDUSTRY_SCHEMA, SERVICE_SCHEMA, get_page_schema
from foyertech_cms.schemas.base import iter_top_level_fields
from foyertech_cms.services.blog_utils import (
    compute_word_count_and_read_time,
    scrub_media_img_tags,
)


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


def _dedupe_tags(tags: list[str]) -> list[str]:
    return list(dict.fromkeys(tag for tag in tags if tag))


def _published_post_slugs_by_author(author_ids: list[int]) -> dict[int, list[str]]:
    slugs_by_author: dict[int, list[str]] = {aid: [] for aid in author_ids}
    if not author_ids:
        return slugs_by_author
    for aid, post_slug in (
        FoyertechBlogPost.objects.filter(author_id__in=author_ids, status="published")
        .order_by("id")
        .values_list("author_id", "slug")
    ):
        slugs_by_author[aid].append(post_slug)
    return slugs_by_author


def _blog_author_tags(
    author: FoyertechBlogAuthor, published_slugs: list[str]
) -> list[str]:
    return _dedupe_tags(
        [
            "collection:blog",
            "collection:blog:authors",
            f"collection:blog:author:{author.slug}",
            *(f"collection:blog:{slug}" for slug in published_slugs),
        ]
    )


def _blog_post_tags(post: FoyertechBlogPost) -> list[str]:
    tags = ["collection:blog", f"collection:blog:{post.slug}"]
    if post.status == "published":
        if post.category_id and post.category:
            tags.extend(
                [
                    "collection:blog:categories",
                    f"collection:blog:category:{post.category.slug}",
                ]
            )
        if post.author_id and post.author:
            tags.extend(
                [
                    "collection:blog:authors",
                    f"collection:blog:author:{post.author.slug}",
                ]
            )
    return _dedupe_tags(tags)


def _matching_blog_posts_q(media_id: int, media_url: str, media_r2_key: str) -> Q:
    query = Q(featured_image_id=media_id) | Q(meta_image_id=media_id)
    if media_url or media_r2_key:
        query |= Q(content_html__icontains="<img")
    return query


def find_referencing_documents(media_id: int) -> list[dict[str, Any]]:
    """Find all CMS documents and blog records referencing `media_id` and their cache tags."""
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

    authors = list(
        FoyertechBlogAuthor.objects.filter(avatar_id=media_id)
        .only("id", "slug")
        .order_by("id")
    )
    if authors:
        published_by_author = _published_post_slugs_by_author([a.id for a in authors])
        for author in authors:
            results.append(
                {
                    "type": "blog_author",
                    "slug": author.slug,
                    "tags": _blog_author_tags(
                        author, published_by_author.get(author.id, [])
                    ),
                }
            )

    media_row = (
        FoyertechMedia.objects.filter(pk=media_id).only("id", "url", "r2_key").first()
    )
    media_url = (media_row.url or "").strip() if media_row else ""
    media_r2_key = (media_row.r2_key or "").strip() if media_row else ""

    for post in (
        FoyertechBlogPost.objects.filter(
            _matching_blog_posts_q(media_id, media_url, media_r2_key)
        )
        .select_related("author", "category")
        .order_by("id")
    ):
        fk_match = post.featured_image_id == media_id or post.meta_image_id == media_id
        inline_match = False
        if not fk_match and (media_url or media_r2_key):
            _, inline_match = scrub_media_img_tags(
                post.content_html or "",
                media_url=media_url,
                r2_key=media_r2_key,
            )
        if not (fk_match or inline_match):
            continue
        results.append(
            {
                "type": "blog_post",
                "slug": post.slug,
                "tags": _blog_post_tags(post),
            }
        )

    return results


def scrub_media_references(media: FoyertechMedia) -> list[str]:
    """Null FK refs and scrub inline <img> tags for `media` across blog authors and posts."""
    if media is None or media.pk is None:
        return []

    tags: list[str] = []

    authors = list(
        FoyertechBlogAuthor.objects.filter(avatar_id=media.id)
        .only("id", "slug")
        .order_by("id")
    )
    if authors:
        author_ids = [a.id for a in authors]
        published_by_author = _published_post_slugs_by_author(author_ids)
        for author in authors:
            tags.extend(
                _blog_author_tags(author, published_by_author.get(author.id, []))
            )
        FoyertechBlogAuthor.objects.filter(id__in=author_ids).update(
            avatar=None,
            updated_at=timezone.now(),
        )

    media_url = (media.url or "").strip()
    media_r2_key = (media.r2_key or "").strip()

    for post in (
        FoyertechBlogPost.objects.filter(
            _matching_blog_posts_q(media.id, media_url, media_r2_key)
        )
        .select_related("author", "category")
        .order_by("id")
    ):
        changed = False
        if post.featured_image_id == media.id:
            post.featured_image = None
            changed = True
        if post.meta_image_id == media.id:
            post.meta_image = None
            changed = True

        original_html = post.content_html or ""
        if media_url or media_r2_key:
            scrubbed_html, html_changed = scrub_media_img_tags(
                original_html,
                media_url=media_url,
                r2_key=media_r2_key,
            )
        else:
            scrubbed_html, html_changed = original_html, False

        if html_changed:
            _, old_auto_read_time = compute_word_count_and_read_time(original_html)
            new_word_count, new_auto_read_time = compute_word_count_and_read_time(
                scrubbed_html
            )
            post.content_html = scrubbed_html
            post.word_count = new_word_count
            current_read_time = (post.read_time or "").strip()
            if not current_read_time or current_read_time == old_auto_read_time:
                post.read_time = new_auto_read_time
            changed = True

        if changed:
            post.save(
                update_fields=[
                    "featured_image",
                    "meta_image",
                    "content_html",
                    "word_count",
                    "read_time",
                    "updated_at",
                ]
            )
            tags.extend(_blog_post_tags(post))

    return _dedupe_tags(tags)
