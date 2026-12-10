"""Idempotent management command to migrate Payload CMS Postgres + Cloudinary data into pegatto_cms."""

from collections import defaultdict
from datetime import datetime, timezone as dt_timezone
import json
import os
from pathlib import Path
from typing import Any

import psycopg2
import psycopg2.extras
import requests
from botocore.exceptions import ClientError
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from pegatto_cms.constants import (
    ASSESSMENT_BAND_CHOICES,
    ASSESSMENT_PRODUCT_CHOICES,
    AUTHOR_ROLE_CHOICES,
    COMMENT_STATUS_CHOICES,
    CRM_SYNC_STATUS_CHOICES,
    LANDING_INDUSTRY_CHOICES,
    NEWSLETTER_SOURCE_CHOICES,
    NEWSLETTER_STATUS_CHOICES,
    PRODUCT_DEMO_CHOICES,
    PUBLISH_STATUS_CHOICES,
    format_slug,
    normalize_tag_name,
)
from pegatto_cms.models import (
    PegattoAssessmentSubmission,
    PegattoAssessmentTemplate,
    PegattoAuthor,
    PegattoCategory,
    PegattoComment,
    PegattoEmailConfig,
    PegattoEmailSettings,
    PegattoLandingPage,
    PegattoMedia,
    PegattoNewsletterSubscriber,
    PegattoPost,
    PegattoProductDemo,
    PegattoTag,
)
from pegatto_cms.services.crypto import encrypt_secret
from pegatto_cms.services.lexical_converter import lexical_to_html
from pegatto_cms.services.r2_storage import upload_bytes_to_r2

_VALID_AUTHOR_ROLES = {choice[0] for choice in AUTHOR_ROLE_CHOICES}
_VALID_PUBLISH_STATUSES = {choice[0] for choice in PUBLISH_STATUS_CHOICES}
_VALID_LANDING_INDUSTRIES = {choice[0] for choice in LANDING_INDUSTRY_CHOICES}
_VALID_PRODUCT_DEMOS = {choice[0] for choice in PRODUCT_DEMO_CHOICES}
_VALID_ASSESSMENT_PRODUCTS = {choice[0] for choice in ASSESSMENT_PRODUCT_CHOICES}
_VALID_ASSESSMENT_BANDS = {choice[0] for choice in ASSESSMENT_BAND_CHOICES}
_VALID_COMMENT_STATUSES = {choice[0] for choice in COMMENT_STATUS_CHOICES}
_VALID_CRM_SYNC_STATUSES = {choice[0] for choice in CRM_SYNC_STATUS_CHOICES}
_VALID_NEWSLETTER_STATUSES = {choice[0] for choice in NEWSLETTER_STATUS_CHOICES}
_VALID_NEWSLETTER_SOURCES = {choice[0] for choice in NEWSLETTER_SOURCE_CHOICES}


def _coerce_int(value: Any) -> int | None:
    """Coerce an integer or numeric string to int, returning None for booleans/blanks."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        cleaned = value.strip()
        if cleaned.lstrip("-").isdigit() and cleaned not in {"", "-"}:
            return int(cleaned)
    return None


def _parse_datetime(value: Any) -> datetime | None:
    """Parse a Postgres timestamp or ISO string into a timezone-aware datetime."""
    if value is None:
        return None
    dt: datetime | None = None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        cleaned = value.strip()
        if cleaned:
            dt = parse_datetime(cleaned)
            if dt is None:
                try:
                    dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
                except ValueError:
                    dt = None
    if dt is None:
        return None
    if getattr(settings, "USE_TZ", True) and timezone.is_naive(dt):
        dt = timezone.make_aware(dt, dt_timezone.utc)
    return dt


def _parse_json_value(value: Any, default: Any = None) -> Any:
    """Parse JSONB string payloads while leaving already-decoded dicts/lists intact."""
    if value is None:
        return default
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return default
        if stripped[0] in {"{", "["}:
            try:
                return json.loads(stripped)
            except json.JSONDecodeError:
                return value
        return value
    return default


def _parse_json_list(value: Any) -> list[Any]:
    """Parse a JSONB array field and guarantee a list return value."""
    parsed = _parse_json_value(value, default=[])
    return parsed if isinstance(parsed, list) else []


def _pick_choice(value: Any, valid_choices: set[str], default: str) -> str:
    """Return value if it belongs to valid_choices, otherwise default."""
    candidate = str(value or "").strip()
    return candidate if candidate in valid_choices else default


def _compute_assessment_band(score: int, raw_band: Any) -> str:
    """Resolve assessment band from source value or score thresholds."""
    candidate = str(raw_band or "").strip().upper()
    if candidate in _VALID_ASSESSMENT_BANDS:
        return candidate
    if score >= 8:
        return "WELL CONNECTED"
    if score >= 4:
        return "PARTLY CONNECTED"
    return "MOSTLY MANUAL"


def _preserve_timestamps(model_cls, pk: int, row: dict[str, Any]) -> None:
    """Update created_at/updated_at directly via queryset to bypass auto_now fields."""
    updates: dict[str, datetime] = {}
    created_at = _parse_datetime(row.get("created_at"))
    updated_at = _parse_datetime(row.get("updated_at"))
    if created_at is not None:
        updates["created_at"] = created_at
    if updated_at is not None:
        updates["updated_at"] = updated_at
    if updates:
        model_cls.objects.filter(pk=pk).update(**updates)


def _find_existing(model_cls, lookup_candidates: list[dict[str, Any]]):
    """Return the first matching row across ordered lookup dicts, or None."""
    for criteria in lookup_candidates:
        if any(v is None or v == "" for v in criteria.values()):
            continue
        obj = model_cls.objects.filter(**criteria).first()
        if obj is not None:
            return obj
    return None


def _upsert_record(
    model_cls,
    lookup_candidates: list[dict[str, Any]],
    defaults: dict[str, Any],
    *,
    dry_run: bool,
    row: dict[str, Any] | None = None,
) -> tuple[Any, str]:
    """Find-or-create/update a model record; perform zero DB writes when dry_run=True."""
    existing = _find_existing(model_cls, lookup_candidates)
    if dry_run:
        return existing, ("updated" if existing is not None else "created")

    if existing is None:
        obj = model_cls.objects.create(**defaults)
        action = "created"
    else:
        for attr, val in defaults.items():
            setattr(existing, attr, val)
        existing.save()
        obj = existing
        action = "updated"

    if row is not None:
        _preserve_timestamps(model_cls, obj.pk, row)
    return obj, action


class Command(BaseCommand):
    """Import Payload CMS Postgres database and Cloudinary media into pegatto_cms."""

    help = (
        "Idempotently migrate live Payload CMS PostgreSQL tables and Cloudinary assets "
        "into pegatto_cms models and Cloudflare R2."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--source-db-url",
            default=None,
            help=(
                "PostgreSQL connection URI for the read-only source Payload DB "
                "(defaults to PEGATTO_SOURCE_DB_URL)."
            ),
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Inspect and report migration actions with zero DB writes and zero R2 uploads.",
        )
        parser.add_argument(
            "--skip-media-upload",
            action="store_true",
            help="Skip downloading from Cloudinary and uploading to R2 (offline/test mode).",
        )

    def _fetch_rows(self, conn, sql: str) -> list[dict[str, Any]]:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql)
            return [dict(row) for row in cur.fetchall()]

    def _import_categories(
        self, conn, *, dry_run: bool, stats: dict[str, dict[str, int]]
    ) -> dict[int, PegattoCategory]:
        rows = self._fetch_rows(
            conn,
            "SELECT id, name, slug, description, updated_at, created_at "
            "FROM categories ORDER BY id",
        )
        category_map: dict[int, PegattoCategory] = {}
        for row in rows:
            legacy_id = _coerce_int(row.get("id"))
            name = ((row.get("name") or "").strip() or f"Category {legacy_id}")[:120]
            slug = ((row.get("slug") or "").strip() or format_slug(name))[:140]
            defaults = {
                "name": name,
                "slug": slug,
                "description": row.get("description") or "",
                "legacy_payload_id": legacy_id,
            }
            obj, action = _upsert_record(
                PegattoCategory,
                [{"legacy_payload_id": legacy_id}, {"slug": slug}, {"name": name}],
                defaults,
                dry_run=dry_run,
                row=row,
            )
            stats["categories"][action] += 1
            if legacy_id is not None and obj is not None:
                category_map[legacy_id] = obj
        return category_map

    def _import_tags(
        self, conn, *, dry_run: bool, stats: dict[str, dict[str, int]]
    ) -> dict[int, PegattoTag]:
        rows = self._fetch_rows(
            conn,
            "SELECT id, name, slug, updated_at, created_at FROM tags ORDER BY id",
        )
        tag_map: dict[int, PegattoTag] = {}
        for row in rows:
            legacy_id = _coerce_int(row.get("id"))
            raw_name = (row.get("name") or row.get("slug") or f"tag{legacy_id}").strip()
            norm_name = (normalize_tag_name(raw_name) or f"#tag{legacy_id}")[:100]
            slug = (
                format_slug((row.get("slug") or "").strip().lstrip("#"))
                or format_slug(norm_name.lstrip("#"))
                or f"tag-{legacy_id}"
            )[:120]
            defaults = {
                "name": norm_name,
                "slug": slug,
                "legacy_payload_id": legacy_id,
            }
            obj, action = _upsert_record(
                PegattoTag,
                [{"legacy_payload_id": legacy_id}, {"name": norm_name}, {"slug": slug}],
                defaults,
                dry_run=dry_run,
                row=row,
            )
            stats["tags"][action] += 1
            if legacy_id is not None and obj is not None:
                tag_map[legacy_id] = obj
        return tag_map

    def _import_media(
        self,
        conn,
        category_map: dict[int, PegattoCategory],
        *,
        dry_run: bool,
        skip_media_upload: bool,
        stats: dict[str, dict[str, int]],
    ) -> tuple[dict[int, PegattoMedia], dict[int, dict[str, str]]]:
        rows = self._fetch_rows(
            conn,
            "SELECT id, alt, caption, notes, category_id, url, filename, mime_type, "
            "filesize, width, height, cloudinary_url, cloudinary_public_id, "
            "resource_type, updated_at, created_at FROM media ORDER BY id",
        )
        media_map: dict[int, PegattoMedia] = {}
        media_lookup: dict[int, dict[str, str]] = {}

        for row in rows:
            legacy_id = _coerce_int(row.get("id"))
            existing = (
                PegattoMedia.objects.filter(legacy_payload_id=legacy_id).first()
                if legacy_id is not None
                else None
            )
            if existing is not None:
                stats["media"]["skipped"] += 1
                media_map[legacy_id] = existing
                media_lookup[legacy_id] = {"url": existing.url, "alt": existing.alt}
                continue

            source_url = (row.get("cloudinary_url") or row.get("url") or "").strip()
            raw_filename = (
                (row.get("filename") or "").strip()
                or (Path(source_url.split("?", 1)[0]).name if source_url else "")
                or f"media-{legacy_id}"
            )
            filename = raw_filename[:255]
            alt = ((row.get("alt") or "").strip() or filename or f"media-{legacy_id}")[:255]
            caption = (row.get("caption") or "")[:500]
            notes = row.get("notes") or ""
            mime_type = (row.get("mime_type") or "application/octet-stream").strip()[:120]
            fallback_rtype = (
                "video"
                if (row.get("resource_type") == "video" or mime_type.startswith("video/"))
                else "image"
            )
            legacy_cloudinary_url = (row.get("cloudinary_url") or "").strip()
            category = category_map.get(_coerce_int(row.get("category_id")))

            if dry_run:
                stats["media"]["created"] += 1
                if legacy_id is not None:
                    media_lookup[legacy_id] = {"url": source_url, "alt": alt}
                continue

            if skip_media_upload:
                r2_key = f"media/{legacy_id}-{filename}"[:512]
                url = (row.get("url") or source_url or f"/{r2_key}")[:1000]
                filesize = _coerce_int(row.get("filesize")) or 0
                width = _coerce_int(row.get("width"))
                height = _coerce_int(row.get("height"))
                resource_type = fallback_rtype
                stored_filename = filename
            else:
                if not source_url:
                    raise CommandError(
                        f"Media row {legacy_id} has neither cloudinary_url nor url."
                    )
                if not source_url.lower().startswith(("http://", "https://")):
                    self.stderr.write(
                        self.style.WARNING(
                            f"Skipping media {legacy_id} ({filename}): "
                            f"unfetchable relative URL '{source_url}' (no Cloudinary URL)."
                        )
                    )
                    stats["media"]["skipped"] += 1
                    continue
                try:
                    resp = requests.get(source_url, timeout=120)
                except requests.RequestException as exc:
                    raise CommandError(
                        f"Failed to download media {legacy_id} from '{source_url}': {exc}"
                    ) from exc

                if resp.status_code != 200 or not resp.content:
                    raise CommandError(
                        f"Media {legacy_id} download failed (status={resp.status_code}, "
                        f"bytes={len(resp.content or b'')}) from '{source_url}'."
                    )

                key_hint = f"{legacy_id}-{filename}" if legacy_id is not None else filename
                try:
                    upload_meta = upload_bytes_to_r2(
                        resp.content,
                        filename,
                        mime_type,
                        key_hint=key_hint,
                        enforce_size_limit=False,
                        fallback_resource_type=fallback_rtype,
                    )
                except (ValueError, ClientError) as exc:
                    raise CommandError(
                        f"Failed to upload media {legacy_id} to R2: {exc}"
                    ) from exc
                r2_key = (upload_meta.get("r2_key") or f"media/{key_hint}")[:512]
                url = (upload_meta.get("url") or "")[:1000]
                if not url:
                    raise CommandError(
                        f"upload_bytes_to_r2 returned empty url for media {legacy_id}."
                    )
                stored_filename = (upload_meta.get("filename") or filename)[:255]
                mime_type = (upload_meta.get("mime_type") or mime_type)[:120]
                resource_type = upload_meta.get("resource_type") or fallback_rtype
                filesize = (
                    upload_meta.get("filesize")
                    if upload_meta.get("filesize") is not None
                    else len(resp.content)
                )
                width = (
                    upload_meta.get("width")
                    if upload_meta.get("width") is not None
                    else _coerce_int(row.get("width"))
                )
                height = (
                    upload_meta.get("height")
                    if upload_meta.get("height") is not None
                    else _coerce_int(row.get("height"))
                )

            media_obj, action = _upsert_record(
                PegattoMedia,
                [{"r2_key": r2_key}],
                {
                    "alt": alt,
                    "caption": caption,
                    "notes": notes,
                    "category": category,
                    "filename": stored_filename,
                    "r2_key": r2_key,
                    "url": url,
                    "mime_type": mime_type,
                    "resource_type": resource_type,
                    "filesize": filesize,
                    "width": width,
                    "height": height,
                    "legacy_cloudinary_url": legacy_cloudinary_url,
                    "legacy_payload_id": legacy_id,
                },
                dry_run=False,
                row=row,
            )
            stats["media"][action] += 1
            if legacy_id is not None:
                media_map[legacy_id] = media_obj
                media_lookup[legacy_id] = {"url": media_obj.url, "alt": media_obj.alt}

        for existing_media in PegattoMedia.objects.exclude(legacy_payload_id=None):
            media_map.setdefault(existing_media.legacy_payload_id, existing_media)
            media_lookup.setdefault(
                existing_media.legacy_payload_id,
                {"url": existing_media.url, "alt": existing_media.alt},
            )
        return media_map, media_lookup

    def _import_authors(
        self,
        conn,
        media_map: dict[int, PegattoMedia],
        *,
        dry_run: bool,
        stats: dict[str, dict[str, int]],
    ) -> dict[int, PegattoAuthor]:
        rows = self._fetch_rows(
            conn,
            "SELECT id, name, role, job_title, avatar_id, bio, email, linkedin, "
            "updated_at, created_at FROM users ORDER BY id",
        )
        author_map: dict[int, PegattoAuthor] = {}
        for row in rows:
            legacy_id = _coerce_int(row.get("id"))
            email = (
                (row.get("email") or "").strip().lower()
                or f"author-{legacy_id}@pegatto.in"
            )
            name = ((row.get("name") or "").strip() or email)[:150]
            defaults = {
                "name": name,
                "email": email,
                "role": _pick_choice(row.get("role"), _VALID_AUTHOR_ROLES, "author"),
                "job_title": (row.get("job_title") or "")[:150],
                "avatar": media_map.get(_coerce_int(row.get("avatar_id"))),
                "bio": row.get("bio") or "",
                "linkedin": (row.get("linkedin") or "")[:500],
                "legacy_payload_id": legacy_id,
            }
            obj, action = _upsert_record(
                PegattoAuthor,
                [{"legacy_payload_id": legacy_id}, {"email__iexact": email}],
                defaults,
                dry_run=dry_run,
                row=row,
            )
            stats["authors"][action] += 1
            if legacy_id is not None and obj is not None:
                author_map[legacy_id] = obj
        return author_map

    def _fetch_tag_rels(
        self, conn, table_name: str, tag_map: dict[int, PegattoTag]
    ) -> dict[int, list[PegattoTag]]:
        rows = self._fetch_rows(
            conn,
            f'SELECT id, "order", parent_id, path, tags_id FROM {table_name} '
            f"WHERE path = 'tags' AND tags_id IS NOT NULL "
            f'ORDER BY parent_id, "order", id',
        )
        grouped: dict[int, list[PegattoTag]] = defaultdict(list)
        for row in rows:
            if row.get("path") != "tags":
                continue
            parent_id = _coerce_int(row.get("parent_id"))
            tag_id = _coerce_int(row.get("tags_id"))
            if parent_id is None or tag_id is None:
                continue
            tag_obj = tag_map.get(tag_id)
            if tag_obj is not None:
                grouped[parent_id].append(tag_obj)
        return grouped

    def _build_post_cta(self, row: dict[str, Any]) -> dict[str, str]:
        badge = (row.get("cta_badge") or "").strip()
        title = (row.get("cta_title") or "").strip()
        description = (row.get("cta_description") or "").strip()
        label = (row.get("cta_label") or "").strip()
        href = (row.get("cta_href") or "").strip()
        if not any((badge, title, description, label, href)):
            return {}
        variant = (row.get("cta_variant") or "primary").strip() or "primary"
        return {
            "badge": badge,
            "title": title,
            "description": description,
            "label": label,
            "href": href,
            "variant": variant,
        }

    def _import_posts(
        self,
        conn,
        category_map: dict[int, PegattoCategory],
        tag_map: dict[int, PegattoTag],
        media_map: dict[int, PegattoMedia],
        media_lookup: dict[int, dict[str, str]],
        author_map: dict[int, PegattoAuthor],
        *,
        dry_run: bool,
        stats: dict[str, dict[str, int]],
    ) -> dict[int, PegattoPost]:
        rows = self._fetch_rows(
            conn,
            "SELECT id, title, subtitle, slug, featured_image_id, excerpt, category_id, "
            "author_id, read_time, content, cta_badge, cta_title, cta_description, "
            "cta_label, cta_href, cta_variant, published_at, scheduled_at, featured, "
            "must_read, trending, views, meta_title, meta_description, meta_image_id, "
            "_status, primary_keyword, secondary_keywords, canonical_url, "
            "updated_at, created_at FROM posts ORDER BY id",
        )
        post_tags_map = self._fetch_tag_rels(conn, "posts_rels", tag_map)
        post_map: dict[int, PegattoPost] = {}

        for row in rows:
            legacy_id = _coerce_int(row.get("id"))
            title = ((row.get("title") or "").strip() or f"Post {legacy_id}")[:255]
            slug = ((row.get("slug") or "").strip() or format_slug(title))[:255]
            parsed_content = _parse_json_value(row.get("content"), default="")
            content_html = lexical_to_html(parsed_content, media_lookup=media_lookup)

            defaults = {
                "title": title,
                "subtitle": (row.get("subtitle") or "")[:300],
                "slug": slug,
                "featured_image": media_map.get(_coerce_int(row.get("featured_image_id"))),
                "excerpt": row.get("excerpt") or "",
                "category": category_map.get(_coerce_int(row.get("category_id"))),
                "author": author_map.get(_coerce_int(row.get("author_id"))),
                "read_time": ((row.get("read_time") or "").strip() or "5 min read")[:60],
                "content_html": content_html,
                "cta": self._build_post_cta(row),
                "status": _pick_choice(row.get("_status"), _VALID_PUBLISH_STATUSES, "draft"),
                "published_at": _parse_datetime(row.get("published_at")),
                "scheduled_at": _parse_datetime(row.get("scheduled_at")),
                "featured": bool(row.get("featured")),
                "must_read": bool(row.get("must_read")),
                "trending": bool(row.get("trending")),
                "views": max(0, _coerce_int(row.get("views")) or 0),
                "primary_keyword": (row.get("primary_keyword") or "")[:60],
                "secondary_keywords": (row.get("secondary_keywords") or "")[:120],
                "canonical_url": (row.get("canonical_url") or "")[:500],
                "meta_title": (row.get("meta_title") or "")[:255],
                "meta_description": row.get("meta_description") or "",
                "meta_image": media_map.get(_coerce_int(row.get("meta_image_id"))),
                "legacy_payload_id": legacy_id,
            }
            obj, action = _upsert_record(
                PegattoPost,
                [{"legacy_payload_id": legacy_id}, {"slug": slug}],
                defaults,
                dry_run=dry_run,
                row=row,
            )
            stats["posts"][action] += 1
            if not dry_run and obj is not None:
                if legacy_id is not None:
                    obj.tags.set(post_tags_map.get(legacy_id, []))
                    post_map[legacy_id] = obj
            elif obj is not None and legacy_id is not None:
                post_map[legacy_id] = obj

        return post_map

    def _fetch_grouped_children(
        self, conn, sql: str, transform
    ) -> dict[int, list[dict[str, Any]]]:
        rows = self._fetch_rows(conn, sql)
        rows.sort(key=lambda r: (_coerce_int(r.get("_order")) or 0, str(r.get("id") or "")))
        grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            parent_id = _coerce_int(row.get("_parent_id"))
            if parent_id is not None:
                grouped[parent_id].append(transform(row))
        return grouped

    def _import_landing_pages(
        self,
        conn,
        tag_map: dict[int, PegattoTag],
        media_map: dict[int, PegattoMedia],
        *,
        dry_run: bool,
        stats: dict[str, dict[str, int]],
    ) -> None:
        rows = self._fetch_rows(
            conn,
            "SELECT id, title, slug, industry, primary_keyword, secondary_keywords, "
            "hero_h1, hero_tagline, hero_description, hero_image_id, primary_cta_text, "
            "primary_cta_href, secondary_cta_text, secondary_cta_href, problem_h2, "
            "problem_pull_out, inside_h2, inside_intro, inside_image_id, roles_h2, "
            "roles_image_id, faq_h2, cta_h2, cta_description, cta_button_text, "
            "cta_button_href, cta_reassurance, meta_title, meta_description, "
            "meta_image_id, _status, canonical_url, updated_at, created_at "
            "FROM landing_pages ORDER BY id",
        )
        problem_map = self._fetch_grouped_children(
            conn,
            "SELECT _order, _parent_id, id, text FROM landing_pages_problem_paragraphs "
            "ORDER BY _parent_id, _order, id",
            lambda r: {"text": r.get("text") or ""},
        )
        modules_map = self._fetch_grouped_children(
            conn,
            "SELECT _order, _parent_id, id, name, description FROM landing_pages_modules "
            "ORDER BY _parent_id, _order, id",
            lambda r: {"name": r.get("name") or "", "description": r.get("description") or ""},
        )
        roles_map = self._fetch_grouped_children(
            conn,
            "SELECT _order, _parent_id, id, role, description FROM landing_pages_roles "
            "ORDER BY _parent_id, _order, id",
            lambda r: {"role": r.get("role") or "", "description": r.get("description") or ""},
        )
        faq_map = self._fetch_grouped_children(
            conn,
            "SELECT _order, _parent_id, id, question, answer FROM landing_pages_faq_items "
            "ORDER BY _parent_id, _order, id",
            lambda r: {"question": r.get("question") or "", "answer": r.get("answer") or ""},
        )
        lp_tags_map = self._fetch_tag_rels(conn, "landing_pages_rels", tag_map)

        for row in rows:
            legacy_id = _coerce_int(row.get("id"))
            title = (row.get("title") or f"Landing {legacy_id}").strip()[:60]
            slug = ((row.get("slug") or "").strip() or format_slug(title))[:200]
            defaults = {
                "title": title,
                "slug": slug,
                "industry": _pick_choice(
                    row.get("industry"), _VALID_LANDING_INDUSTRIES, "pegatto-education"
                ),
                "status": _pick_choice(row.get("_status"), _VALID_PUBLISH_STATUSES, "draft"),
                "hero_h1": (row.get("hero_h1") or "")[:140],
                "hero_tagline": (row.get("hero_tagline") or "Connect. Automate. Grow.")[:100],
                "hero_description": row.get("hero_description") or "",
                "hero_image": media_map.get(_coerce_int(row.get("hero_image_id"))),
                "primary_cta_text": (row.get("primary_cta_text") or "Book a demo")[:50],
                "primary_cta_href": (row.get("primary_cta_href") or "/contact?intent=demo")[:255],
                "secondary_cta_text": (row.get("secondary_cta_text") or "Talk to our team")[:50],
                "secondary_cta_href": (
                    row.get("secondary_cta_href") or "/contact?intent=consult"
                )[:255],
                "problem_h2": (row.get("problem_h2") or "")[:140],
                "problem_paragraphs": problem_map.get(legacy_id, []),
                "problem_pull_out": row.get("problem_pull_out") or "",
                "inside_h2": (row.get("inside_h2") or "")[:140],
                "inside_intro": (
                    row.get("inside_intro")
                    or "Everything below writes to that record. Nothing is entered twice."
                ),
                "inside_image": media_map.get(_coerce_int(row.get("inside_image_id"))),
                "modules": modules_map.get(legacy_id, []),
                "roles_h2": (row.get("roles_h2") or "")[:120],
                "roles_image": media_map.get(_coerce_int(row.get("roles_image_id"))),
                "roles": roles_map.get(legacy_id, []),
                "faq_h2": (row.get("faq_h2") or "Frequently Asked Questions")[:100],
                "faq_items": faq_map.get(legacy_id, []),
                "cta_h2": (row.get("cta_h2") or "")[:140],
                "cta_description": row.get("cta_description") or "",
                "cta_button_text": (row.get("cta_button_text") or "Book a demo")[:50],
                "cta_button_href": (row.get("cta_button_href") or "/contact?intent=demo")[:255],
                "cta_reassurance": (
                    row.get("cta_reassurance")
                    or "No obligation. We will show you only the areas relevant to your school."
                )[:250],
                "primary_keyword": (row.get("primary_keyword") or "")[:100],
                "secondary_keywords": (row.get("secondary_keywords") or "")[:300],
                "canonical_url": (row.get("canonical_url") or "")[:500],
                "meta_title": (row.get("meta_title") or "")[:255],
                "meta_description": row.get("meta_description") or "",
                "meta_image": media_map.get(_coerce_int(row.get("meta_image_id"))),
                "legacy_payload_id": legacy_id,
            }
            obj, action = _upsert_record(
                PegattoLandingPage,
                [{"legacy_payload_id": legacy_id}, {"slug": slug}],
                defaults,
                dry_run=dry_run,
                row=row,
            )
            stats["landing_pages"][action] += 1
            if not dry_run and obj is not None and legacy_id is not None:
                obj.tags.set(lp_tags_map.get(legacy_id, []))

    def _import_product_demos(
        self,
        conn,
        media_map: dict[int, PegattoMedia],
        *,
        dry_run: bool,
        stats: dict[str, dict[str, int]],
    ) -> None:
        rows = self._fetch_rows(
            conn,
            "SELECT id, title, slug, product, video_id, custom_thumbnail_id, "
            "thumbnail_url, updated_at, created_at FROM product_demos ORDER BY id",
        )
        for row in rows:
            legacy_id = _coerce_int(row.get("id"))
            title = (row.get("title") or f"Demo {legacy_id}").strip()[:200]
            slug = ((row.get("slug") or "").strip() or format_slug(title))[:200]
            custom_thumb = media_map.get(_coerce_int(row.get("custom_thumbnail_id")))
            defaults = {
                "title": title,
                "slug": slug,
                "product": _pick_choice(
                    row.get("product"), _VALID_PRODUCT_DEMOS, "education"
                ),
                "video": media_map.get(_coerce_int(row.get("video_id"))),
                "custom_thumbnail": custom_thumb,
                # PegattoProductDemo.save() sets thumbnail_url from custom_thumbnail.url
                "thumbnail_url": custom_thumb.url if custom_thumb else "",
                "legacy_payload_id": legacy_id,
            }
            _, action = _upsert_record(
                PegattoProductDemo,
                [{"legacy_payload_id": legacy_id}, {"slug": slug}],
                defaults,
                dry_run=dry_run,
                row=row,
            )
            stats["product_demos"][action] += 1

    def _import_assessment_templates(
        self, conn, *, dry_run: bool, stats: dict[str, dict[str, int]]
    ) -> None:
        templates = self._fetch_rows(
            conn,
            "SELECT id, product, intro_heading, intro_lead, updated_at, created_at "
            "FROM assessment_templates ORDER BY id",
        )
        questions = self._fetch_rows(
            conn,
            "SELECT _order, _parent_id, id, question, gap "
            "FROM assessment_templates_questions ORDER BY _parent_id, _order, id",
        )
        options = self._fetch_rows(
            conn,
            "SELECT _order, _parent_id, id, text, score "
            "FROM assessment_templates_questions_options ORDER BY _parent_id, _order, id",
        )

        options.sort(key=lambda r: (_coerce_int(r.get("_order")) or 0, str(r.get("id") or "")))
        options_by_q: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for opt in options:
            q_parent_key = str(opt.get("_parent_id") or "")
            if not q_parent_key:
                continue
            options_by_q[q_parent_key].append(
                {
                    "text": opt.get("text") or "",
                    "score": _coerce_int(opt.get("score")) or 0,
                }
            )

        questions.sort(key=lambda r: (_coerce_int(r.get("_order")) or 0, str(r.get("id") or "")))
        questions_by_tpl: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for q in questions:
            tpl_id = _coerce_int(q.get("_parent_id"))
            if tpl_id is None:
                continue
            questions_by_tpl[tpl_id].append(
                {
                    "id": str(q.get("id") or ""),
                    "question": q.get("question") or "",
                    "options": options_by_q.get(str(q.get("id") or ""), []),
                    "gap": q.get("gap") or "",
                }
            )

        for row in templates:
            legacy_id = _coerce_int(row.get("id"))
            product = _pick_choice(
                row.get("product"), _VALID_ASSESSMENT_PRODUCTS, "education"
            )
            built_questions = []
            for idx, q_item in enumerate(questions_by_tpl.get(legacy_id, []), start=1):
                q_id = q_item["id"] or f"{product}-q{idx}"
                built_questions.append({**q_item, "id": q_id})

            defaults = {
                "product": product,
                "intro_heading": (row.get("intro_heading") or "")[:100],
                "intro_lead": (row.get("intro_lead") or "")[:250],
                "questions": built_questions,
                "legacy_payload_id": legacy_id,
            }
            _, action = _upsert_record(
                PegattoAssessmentTemplate,
                [{"legacy_payload_id": legacy_id}, {"product": product}],
                defaults,
                dry_run=dry_run,
                row=row,
            )
            stats["assessment_templates"][action] += 1

    def _import_newsletter_subscribers(
        self, conn, *, dry_run: bool, stats: dict[str, dict[str, int]]
    ) -> None:
        rows = self._fetch_rows(
            conn,
            "SELECT id, email, name, status, source, unsubscribed_at, updated_at, created_at "
            "FROM newsletter_subscribers ORDER BY id",
        )
        for row in rows:
            legacy_id = _coerce_int(row.get("id"))
            email = (row.get("email") or "").strip().lower()
            if not email:
                self.stderr.write(
                    self.style.WARNING(
                        f"Skipping newsletter_subscriber {legacy_id} with blank email."
                    )
                )
                stats["newsletter_subscribers"]["skipped"] += 1
                continue

            defaults = {
                "email": email,
                "name": (row.get("name") or "")[:200],
                "status": _pick_choice(
                    row.get("status"), _VALID_NEWSLETTER_STATUSES, "active"
                ),
                "source": _pick_choice(
                    row.get("source"), _VALID_NEWSLETTER_SOURCES, "blog_cta"
                ),
                "unsubscribed_at": _parse_datetime(row.get("unsubscribed_at")),
                "legacy_payload_id": legacy_id,
            }
            _, action = _upsert_record(
                PegattoNewsletterSubscriber,
                [{"legacy_payload_id": legacy_id}, {"email__iexact": email}],
                defaults,
                dry_run=dry_run,
                row=row,
            )
            stats["newsletter_subscribers"][action] += 1

    def _import_assessment_submissions(
        self, conn, *, dry_run: bool, stats: dict[str, dict[str, int]]
    ) -> None:
        lead_rows = self._fetch_rows(
            conn,
            "SELECT id, name, email, phone, country_code, company, page_url, "
            "requested_demo, demo_requested_at, crm_sync_status, crm_lead_id, crm_error "
            "FROM leads",
        )
        leads_by_id: dict[int, dict[str, Any]] = {}
        for lead in lead_rows:
            lead_id = _coerce_int(lead.get("id"))
            if lead_id is not None:
                leads_by_id[lead_id] = lead

        sub_rows = self._fetch_rows(
            conn,
            "SELECT id, lead_ref_id, product, score, max_score, band, answers, "
            "gap_findings, strengths, crm_sync_status, crm_lead_id, crm_error, "
            "updated_at, created_at FROM assessment_submissions ORDER BY id",
        )
        for row in sub_rows:
            legacy_id = _coerce_int(row.get("id"))
            lead_ref_id = _coerce_int(row.get("lead_ref_id"))
            lead = leads_by_id.get(lead_ref_id) or {}

            score = _coerce_int(row.get("score")) or 0
            max_score = _coerce_int(row.get("max_score")) or 10
            requested_demo_raw = (
                lead.get("requested_demo")
                if lead and lead.get("requested_demo") is not None
                else row.get("requested_demo")
            )
            requested_demo = bool(requested_demo_raw)
            demo_requested_at = _parse_datetime(
                lead.get("demo_requested_at") or row.get("demo_requested_at")
            )
            crm_sync_raw = row.get("crm_sync_status") or lead.get("crm_sync_status")

            defaults = {
                "submitter_name": (
                    lead.get("name") or row.get("submitter_name") or ""
                ).strip()[:200],
                "submitter_email": (
                    lead.get("email") or row.get("submitter_email") or ""
                ).strip().lower(),
                "submitter_company": (
                    lead.get("company") or row.get("submitter_company") or ""
                ).strip()[:255],
                "submitter_phone": (
                    lead.get("phone") or row.get("submitter_phone") or ""
                ).strip()[:50],
                "country_code": (
                    lead.get("country_code") or row.get("country_code") or ""
                ).strip()[:16],
                "page_url": (
                    lead.get("page_url") or row.get("page_url") or ""
                ).strip()[:500],
                "requested_demo": requested_demo,
                "demo_requested_at": demo_requested_at,
                "product": _pick_choice(
                    row.get("product"), _VALID_ASSESSMENT_PRODUCTS, "education"
                ),
                "score": score,
                "max_score": max_score,
                "band": _compute_assessment_band(score, row.get("band")),
                "answers": _parse_json_list(row.get("answers")),
                "gap_findings": _parse_json_list(row.get("gap_findings")),
                "strengths": _parse_json_list(row.get("strengths")),
                "crm_sync_status": _pick_choice(
                    crm_sync_raw, _VALID_CRM_SYNC_STATUSES, "pending"
                ),
                "crm_lead_id": (
                    row.get("crm_lead_id") or lead.get("crm_lead_id") or ""
                )[:120],
                "crm_error": row.get("crm_error") or lead.get("crm_error") or "",
                "legacy_payload_id": legacy_id,
            }
            _, action = _upsert_record(
                PegattoAssessmentSubmission,
                [{"legacy_payload_id": legacy_id}],
                defaults,
                dry_run=dry_run,
                row=row,
            )
            stats["assessment_submissions"][action] += 1

    def _import_comments(
        self,
        conn,
        post_map: dict[int, PegattoPost],
        *,
        dry_run: bool,
        stats: dict[str, dict[str, int]],
    ) -> None:
        rows = self._fetch_rows(
            conn,
            "SELECT id, post_id, parent_id, commenter_name, commenter_email, content, "
            "status, is_author, likes_count, updated_at, created_at "
            "FROM comments ORDER BY parent_id NULLS FIRST, id",
        )
        top_level = [r for r in rows if _coerce_int(r.get("parent_id")) is None]
        replies = sorted(
            [r for r in rows if _coerce_int(r.get("parent_id")) is not None],
            key=lambda r: _coerce_int(r.get("id")) or 0,
        )

        comment_map: dict[int, PegattoComment] = {}
        for existing in PegattoComment.objects.exclude(legacy_payload_id=None):
            comment_map[existing.legacy_payload_id] = existing

        for row in [*top_level, *replies]:
            legacy_id = _coerce_int(row.get("id"))
            post_id = _coerce_int(row.get("post_id"))
            post_obj = post_map.get(post_id) if post_id is not None else None
            if post_obj is None and not dry_run:
                self.stderr.write(
                    self.style.WARNING(
                        f"Skipping comment {legacy_id}: referenced post {post_id} not found."
                    )
                )
                stats["comments"]["skipped"] += 1
                continue

            parent_legacy_id = _coerce_int(row.get("parent_id"))
            parent_obj = (
                comment_map.get(parent_legacy_id) if parent_legacy_id is not None else None
            )
            if parent_legacy_id is not None and parent_obj is None and not dry_run:
                self.stderr.write(
                    self.style.WARNING(
                        f"Comment {legacy_id} references missing parent {parent_legacy_id}; importing as top-level."
                    )
                )

            defaults = {
                "post": post_obj,
                "parent": parent_obj,
                "commenter_name": (row.get("commenter_name") or "Anonymous").strip()[:100],
                "commenter_email": (row.get("commenter_email") or "").strip().lower()[:254],
                "content": row.get("content") or "",
                "status": _pick_choice(
                    row.get("status"), _VALID_COMMENT_STATUSES, "published"
                ),
                "is_author": bool(row.get("is_author")),
                "likes_count": max(0, _coerce_int(row.get("likes_count")) or 0),
                "legacy_payload_id": legacy_id,
            }
            obj, action = _upsert_record(
                PegattoComment,
                [{"legacy_payload_id": legacy_id}],
                defaults,
                dry_run=dry_run,
                row=row,
            )
            stats["comments"][action] += 1
            if legacy_id is not None and obj is not None:
                comment_map[legacy_id] = obj

    def _import_email_settings(
        self, conn, *, dry_run: bool, stats: dict[str, dict[str, int]]
    ) -> None:
        settings_rows = self._fetch_rows(
            conn,
            "SELECT id, enabled, channels_notify_contact, channels_notify_product_enquiry, "
            "channels_notify_assessment_submission, channels_notify_assessment_demo, "
            "channels_notify_newsletter, channels_notify_comments "
            "FROM email_settings ORDER BY id",
        )
        if not settings_rows:
            return

        recipient_rows = self._fetch_rows(
            conn,
            "SELECT _order, _parent_id, id, email FROM email_settings_recipient_emails "
            "ORDER BY _parent_id, _order, id",
        )
        recipient_rows.sort(
            key=lambda r: (_coerce_int(r.get("_order")) or 0, str(r.get("id") or ""))
        )
        recipients_by_parent: dict[int, list[str]] = defaultdict(list)
        for r in recipient_rows:
            parent_id = _coerce_int(r.get("_parent_id"))
            email = (r.get("email") or "").strip().lower()
            if parent_id is not None and email:
                recipients_by_parent[parent_id].append(email)

        row = settings_rows[0]
        row_id = _coerce_int(row.get("id"))
        recipients = recipients_by_parent.get(row_id, []) or ["admin@pegatto.in"]

        if dry_run:
            stats["email_settings"]["updated"] += 1
            return

        obj = PegattoEmailSettings.get_solo()
        obj.enabled = True if row.get("enabled") is None else bool(row.get("enabled"))
        obj.notify_contact = (
            True
            if row.get("channels_notify_contact") is None
            else bool(row.get("channels_notify_contact"))
        )
        obj.notify_product_enquiry = (
            True
            if row.get("channels_notify_product_enquiry") is None
            else bool(row.get("channels_notify_product_enquiry"))
        )
        obj.notify_assessment_submission = (
            True
            if row.get("channels_notify_assessment_submission") is None
            else bool(row.get("channels_notify_assessment_submission"))
        )
        obj.notify_assessment_demo = (
            True
            if row.get("channels_notify_assessment_demo") is None
            else bool(row.get("channels_notify_assessment_demo"))
        )
        obj.notify_newsletter = (
            False
            if row.get("channels_notify_newsletter") is None
            else bool(row.get("channels_notify_newsletter"))
        )
        obj.notify_comments = (
            True
            if row.get("channels_notify_comments") is None
            else bool(row.get("channels_notify_comments"))
        )
        obj.recipient_emails = recipients
        obj.save()
        stats["email_settings"]["updated"] += 1

    def _seed_initial_smtp(
        self, *, dry_run: bool, stats: dict[str, dict[str, int]]
    ) -> None:
        host = (os.getenv("PEGATTO_INITIAL_SMTP_HOST") or "").strip()
        if not host:
            return
        if PegattoEmailConfig.objects.count() > 0:
            stats["email_configs"]["skipped"] += 1
            return
        if dry_run:
            stats["email_configs"]["created"] += 1
            return

        port = _coerce_int(os.getenv("PEGATTO_INITIAL_SMTP_PORT")) or 587
        secure_raw = (os.getenv("PEGATTO_INITIAL_SMTP_SECURE") or "").strip().lower()
        secure = secure_raw in {"1", "true", "yes", "on"}
        user = (os.getenv("PEGATTO_INITIAL_SMTP_USER") or "").strip()
        password = os.getenv("PEGATTO_INITIAL_SMTP_PASS") or ""
        from_name = (os.getenv("PEGATTO_INITIAL_SMTP_FROM_NAME") or "Pegatto").strip()
        from_email = (
            (os.getenv("PEGATTO_INITIAL_SMTP_FROM_EMAIL") or "").strip()
            or user
            or "noreply@pegatto.in"
        )
        reply_to = (os.getenv("PEGATTO_INITIAL_SMTP_REPLY_TO") or "").strip()

        PegattoEmailConfig.objects.create(
            name="Default SMTP",
            purpose="default",
            is_active=True,
            is_default=True,
            host=host[:255],
            port=port,
            secure=secure,
            user=user[:255],
            password_encrypted=encrypt_secret(password) if password else "",
            from_name=from_name[:150],
            from_email=from_email,
            reply_to=reply_to,
        )
        stats["email_configs"]["created"] += 1

    def _run_import(
        self,
        conn,
        *,
        dry_run: bool,
        skip_media_upload: bool,
        stats: dict[str, dict[str, int]],
    ) -> None:
        category_map = self._import_categories(conn, dry_run=dry_run, stats=stats)
        tag_map = self._import_tags(conn, dry_run=dry_run, stats=stats)
        media_map, media_lookup = self._import_media(
            conn,
            category_map,
            dry_run=dry_run,
            skip_media_upload=skip_media_upload,
            stats=stats,
        )
        if dry_run:
            self._import_dependent_entities(
                conn,
                category_map,
                tag_map,
                media_map,
                media_lookup,
                dry_run=True,
                stats=stats,
            )
        else:
            with transaction.atomic():
                self._import_dependent_entities(
                    conn,
                    category_map,
                    tag_map,
                    media_map,
                    media_lookup,
                    dry_run=False,
                    stats=stats,
                )

    def _import_dependent_entities(
        self,
        conn,
        category_map: dict[int, PegattoCategory],
        tag_map: dict[int, PegattoTag],
        media_map: dict[int, PegattoMedia],
        media_lookup: dict[int, dict[str, str]],
        *,
        dry_run: bool,
        stats: dict[str, dict[str, int]],
    ) -> None:
        author_map = self._import_authors(
            conn, media_map, dry_run=dry_run, stats=stats
        )
        post_map = self._import_posts(
            conn,
            category_map,
            tag_map,
            media_map,
            media_lookup,
            author_map,
            dry_run=dry_run,
            stats=stats,
        )
        self._import_landing_pages(
            conn, tag_map, media_map, dry_run=dry_run, stats=stats
        )
        self._import_product_demos(
            conn, media_map, dry_run=dry_run, stats=stats
        )
        self._import_assessment_templates(conn, dry_run=dry_run, stats=stats)
        self._import_newsletter_subscribers(conn, dry_run=dry_run, stats=stats)
        self._import_assessment_submissions(conn, dry_run=dry_run, stats=stats)
        self._import_comments(conn, post_map, dry_run=dry_run, stats=stats)
        self._import_email_settings(conn, dry_run=dry_run, stats=stats)
        self._seed_initial_smtp(dry_run=dry_run, stats=stats)

    def handle(self, *args, **options):
        source_db_url = (
            (options.get("source_db_url") or "").strip()
            or (os.getenv("PEGATTO_SOURCE_DB_URL") or "").strip()
        )
        if not source_db_url:
            raise CommandError(
                "Source DB URI is required via --source-db-url or PEGATTO_SOURCE_DB_URL."
            )

        dry_run = bool(options.get("dry_run"))
        skip_media_upload = bool(options.get("skip_media_upload"))
        if (
            not dry_run
            and not skip_media_upload
            and (os.getenv("PEGATTO_R2_BUCKET") or "").strip()
            and not (os.getenv("PEGATTO_R2_PUBLIC_URL") or "").strip()
        ):
            raise CommandError(
                "PEGATTO_R2_PUBLIC_URL must be set when PEGATTO_R2_BUCKET is configured."
            )
        stats: dict[str, dict[str, int]] = defaultdict(
            lambda: {"created": 0, "updated": 0, "skipped": 0}
        )

        conn = psycopg2.connect(source_db_url)
        try:
            conn.set_session(readonly=True)
            self._run_import(
                conn,
                dry_run=dry_run,
                skip_media_upload=skip_media_upload,
                stats=stats,
            )
        finally:
            conn.close()

        summary_lines = [
            f"{entity}: created={counts['created']}, updated={counts['updated']}, skipped={counts['skipped']}"
            for entity, counts in stats.items()
        ]
        prefix = "[DRY RUN] " if dry_run else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefix}Pegatto Payload import summary:\n" + "\n".join(summary_lines)
            )
        )

        if not dry_run and not skip_media_upload:
            media_cloud = PegattoMedia.objects.filter(
                url__icontains="res.cloudinary.com"
            ).count()
            post_cloud = PegattoPost.objects.filter(
                content_html__icontains="res.cloudinary.com"
            ).count()
            demo_cloud = PegattoProductDemo.objects.filter(
                thumbnail_url__icontains="res.cloudinary.com"
            ).count()
            total_cloud = media_cloud + post_cloud + demo_cloud
            if total_cloud > 0:
                raise CommandError(
                    "Post-import verification failed: res.cloudinary.com URLs remain "
                    f"(media={media_cloud}, posts={post_cloud}, product_demos={demo_cloud})."
                )
