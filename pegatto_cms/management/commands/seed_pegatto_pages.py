"""Idempotent management command to seed the 6 PegattoPage and 5 PegattoProductPage docs."""

from collections import defaultdict
import hashlib
from io import BytesIO
import mimetypes
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
import urllib.request

from botocore.exceptions import ClientError
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from PIL import Image

from pegatto_cms.constants import PAGE_TITLES, PRODUCT_PAGE_META
from pegatto_cms.models import PegattoMedia, PegattoPage, PegattoProductPage
from pegatto_cms.schemas import PRODUCT_PAGE_SCHEMA, get_page_schema, validate_content
from pegatto_cms.services.r2_storage import (
    VIDEO_EXTENSIONS,
    _sanitize_filename,
    _sanitize_key_hint,
    upload_bytes_to_r2,
)
from pegatto_cms.management.commands._seed_data_pages import build_page_payload
from pegatto_cms.management.commands._seed_data_products import (
    build_product_page_payload,
)

_REQUEST_TIMEOUT_SECONDS = 20
_USER_AGENT = "Mozilla/5.0 PegattoCMS-Seeder/1.0"
_ALLOWED_GENERIC_MIMES = frozenset(
    {"application/octet-stream", "binary/octet-stream"}
)


def _is_disallowed_remote_mime(content_type: str) -> bool:
    """Return True when an explicit MIME type is clearly non-image/non-video."""
    mime = (content_type or "").split(";", 1)[0].strip().lower()
    if not mime:
        return False
    if mime.startswith(("image/", "video/")) or mime in _ALLOWED_GENERIC_MIMES:
        return False
    return True


def _resolve_public_dir(source_dir: Path) -> Path:
    """Resolve the `public/` directory under `source_dir`."""
    candidate = source_dir / "public"
    if candidate.is_dir():
        return candidate
    if source_dir.name == "public" and source_dir.is_dir():
        return source_dir
    return candidate


def _guess_local_mime_and_type(file_path: Path) -> tuple[str, str]:
    """Guess MIME type and fallback resource_type ('image'|'video') for a local file."""
    guessed, _ = mimetypes.guess_type(file_path.name)
    ext = file_path.suffix.lower()
    if ext in VIDEO_EXTENSIONS or (guessed and guessed.startswith("video/")):
        return guessed or "video/mp4", "video"
    return guessed or "application/octet-stream", "image"


def _extract_remote_content_type(resp: Any, safe_filename: str, raw_bytes: bytes) -> str:
    """Resolve Content-Type from HTTP response headers, filename, or Pillow inspection."""
    headers = getattr(resp, "headers", None)
    if headers is not None and hasattr(headers, "get"):
        raw_ct = headers.get("Content-Type")
        if isinstance(raw_ct, str) and raw_ct.strip():
            return raw_ct.split(";", 1)[0].strip()

    guessed, _ = mimetypes.guess_type(safe_filename)
    if guessed:
        return guessed

    try:
        with Image.open(BytesIO(raw_bytes)) as img:
            if img.format and img.format in Image.MIME:
                return Image.MIME[img.format]
    except Exception:
        pass
    return ""


class _SeedAssetResolver:
    """Resolves local and remote media assets idempotently into PegattoMedia IDs."""

    def __init__(
        self,
        *,
        source_dir: Path,
        dry_run: bool,
        skip_remote_media: bool,
        stderr,
        style,
    ) -> None:
        self.source_dir = source_dir
        self.public_dir = _resolve_public_dir(source_dir)
        self.public_dir_exists = self.public_dir.is_dir()
        self.dry_run = dry_run
        self.skip_remote_media = skip_remote_media
        self.stderr = stderr
        self.style = style
        self._cache: dict[tuple[str, str, tuple[str, ...]], int | None] = {}
        self._warned_missing_source_dir = False
        self.stats: dict[str, int] = defaultdict(int)

        if not self.public_dir_exists:
            self._warn(
                f"Source directory '{self.public_dir}' does not exist; local media "
                "fields will be left null unless already present in PegattoMedia."
            )
            self._warned_missing_source_dir = True

    def _warn(self, message: str) -> None:
        self.stats["warnings"] += 1
        self.stderr.write(self.style.WARNING(message))

    def _find_existing_media(self, notes_tag: str, key_hint: str) -> PegattoMedia | None:
        sanitized_hint = _sanitize_key_hint(key_hint)
        query = Q(notes=notes_tag)
        if sanitized_hint:
            query |= Q(r2_key__endswith=f"/{sanitized_hint}") | Q(r2_key=sanitized_hint)
        return PegattoMedia.objects.filter(query).order_by("id").first()

    def _persist_uploaded_media(
        self,
        *,
        raw_bytes: bytes,
        filename: str,
        content_type: str,
        key_hint: str,
        notes_tag: str,
        alt: str,
        fallback_resource_type: str,
    ) -> PegattoMedia:
        upload_meta = upload_bytes_to_r2(
            raw_bytes,
            filename,
            content_type,
            key_hint=key_hint,
            enforce_size_limit=False,
            fallback_resource_type=fallback_resource_type,
        )
        return PegattoMedia.objects.create(
            alt=(alt or filename)[:255],
            caption="",
            notes=notes_tag,
            filename=(upload_meta.get("filename") or filename)[:255],
            r2_key=upload_meta["r2_key"][:512],
            url=upload_meta["url"][:1000],
            mime_type=(upload_meta.get("mime_type") or content_type)[:120],
            resource_type=upload_meta.get("resource_type") or fallback_resource_type,
            filesize=upload_meta.get("filesize") or len(raw_bytes),
            width=upload_meta.get("width"),
            height=upload_meta.get("height"),
        )

    def resolve(
        self,
        source: str,
        *,
        alt: str,
        fallback_sources: tuple[str, ...] = (),
    ) -> int | None:
        """Resolve a local path or remote URL to a PegattoMedia primary key or None."""
        cleaned = (source or "").strip()
        if not cleaned:
            return None
        kind = "remote" if cleaned.startswith(("http://", "https://")) else "local"
        cache_key = (kind, cleaned, fallback_sources)
        if cache_key in self._cache:
            return self._cache[cache_key]

        if kind == "remote":
            media_id = self._resolve_remote(cleaned, alt=alt)
        else:
            media_id = self._resolve_local(
                cleaned, alt=alt, fallback_sources=fallback_sources
            )
        self._cache[cache_key] = media_id
        return media_id

    def _resolve_local(
        self,
        source: str,
        *,
        alt: str,
        fallback_sources: tuple[str, ...],
    ) -> int | None:
        candidates = [s.lstrip("/") for s in (source, *fallback_sources) if s.strip()]
        for rel_posix in candidates:
            existing = self._find_existing_media(
                f"seed-source:local:{rel_posix}",
                f"pegatto-static/local/{rel_posix}",
            )
            if existing is not None:
                self.stats["reused"] += 1
                return existing.id

        chosen_rel: str | None = None
        chosen_path: Path | None = None
        if self.public_dir_exists:
            for rel_posix in candidates:
                candidate_path = self.public_dir / rel_posix
                if candidate_path.is_file():
                    chosen_rel = rel_posix
                    chosen_path = candidate_path
                    break

        if chosen_rel is None or chosen_path is None:
            if not self._warned_missing_source_dir:
                self._warn(f"Missing local media asset '{source}' under '{self.public_dir}'.")
            return None

        if self.dry_run:
            self.stats["would_upload"] += 1
            return None

        key_hint = f"pegatto-static/local/{chosen_rel}"
        notes_tag = f"seed-source:local:{chosen_rel}"
        content_type, fallback_rtype = _guess_local_mime_and_type(chosen_path)
        try:
            media_obj = self._persist_uploaded_media(
                raw_bytes=chosen_path.read_bytes(),
                filename=chosen_path.name,
                content_type=content_type,
                key_hint=key_hint,
                notes_tag=notes_tag,
                alt=alt,
                fallback_resource_type=fallback_rtype,
            )
        except ValueError as exc:
            self._warn(f"Skipping invalid local media '{chosen_rel}': {exc}")
            return None
        except ClientError as exc:
            raise CommandError(
                f"R2 upload failed for local asset '{chosen_rel}': {exc}"
            ) from exc

        self.stats["created"] += 1
        return media_obj.id

    def _resolve_remote(self, url: str, *, alt: str) -> int | None:
        sha1_12 = hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]
        raw_name = Path(urlparse(url).path).name or "image.png"
        safe_filename = _sanitize_filename(raw_name)
        key_hint = f"pegatto-static/remote/{sha1_12}-{safe_filename}"
        notes_tag = f"seed-source:remote:{url}"

        existing = self._find_existing_media(notes_tag, key_hint)
        if existing is not None:
            self.stats["reused"] += 1
            return existing.id

        if self.skip_remote_media:
            self.stats["skipped"] += 1
            return None

        if self.dry_run:
            self.stats["would_upload"] += 1
            return None

        req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=_REQUEST_TIMEOUT_SECONDS) as resp:
                headers = getattr(resp, "headers", None)
                raw_header_ct = (
                    headers.get("Content-Type")
                    if headers is not None and hasattr(headers, "get")
                    else ""
                )
                header_mime = (
                    raw_header_ct.split(";", 1)[0].strip().lower()
                    if isinstance(raw_header_ct, str)
                    else ""
                )
                if _is_disallowed_remote_mime(header_mime):
                    self._warn(
                        f"Skipping remote media '{url}': Unsupported media type '{header_mime}'."
                    )
                    return None

                raw_bytes = resp.read()
                content_type = _extract_remote_content_type(
                    resp, safe_filename, raw_bytes
                )
                resolved_mime = (content_type or "").split(";", 1)[0].strip().lower()
                if _is_disallowed_remote_mime(resolved_mime):
                    self._warn(
                        f"Skipping remote media '{url}': Unsupported media type '{resolved_mime}'."
                    )
                    return None
            media_obj = self._persist_uploaded_media(
                raw_bytes=raw_bytes,
                filename=safe_filename,
                content_type=content_type,
                key_hint=key_hint,
                notes_tag=notes_tag,
                alt=alt,
                fallback_resource_type="image",
            )
        except (URLError, HTTPError, TimeoutError, ValueError, OSError) as exc:
            self._warn(f"Skipping remote media '{url}': {exc}")
            return None
        except ClientError as exc:
            raise CommandError(
                f"R2 upload failed for remote media '{url}': {exc}"
            ) from exc

        self.stats["created"] += 1
        return media_obj.id


class Command(BaseCommand):
    """Idempotently seed all 6 PegattoPage and 5 PegattoProductPage CMS records."""

    help = (
        "Idempotently seed all 6 PegattoPage and 5 PegattoProductPage records from "
        "Pegatto's canonical marketing copy and upload local/remote static media to R2."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate payloads and report actions without writing DB rows or media files.",
        )
        parser.add_argument(
            "--overwrite",
            action="store_true",
            help="Overwrite existing non-empty page and product documents with canonical data.",
        )
        parser.add_argument(
            "--source-dir",
            default=str(Path(settings.BASE_DIR).parent / "pegatto-website"),
            help="Path to the pegatto-website repository containing public/ static assets.",
        )
        parser.add_argument(
            "--skip-remote-media",
            action="store_true",
            help="Skip downloading remote stock images (leave unseeded remote image fields null).",
        )

    def _process_document(
        self,
        *,
        model_cls,
        slug: str,
        title: str,
        display_order: int | None,
        schema: dict[str, Any],
        payload_builder,
        resolver: _SeedAssetResolver,
        overwrite: bool,
        dry_run: bool,
        doc_stats: dict[str, int],
    ) -> None:
        existing = model_cls.objects.filter(slug=slug).first()
        is_missing = existing is None
        is_empty = existing is not None and not existing.content
        should_write = is_missing or is_empty or overwrite

        if not should_write:
            doc_stats["skipped"] += 1
            tag = "DRY RUN: SKIPPED" if dry_run else "SKIPPED"
            self.stdout.write(f"  [{tag}] {model_cls.__name__}({slug})")
            return

        payload = payload_builder(slug, resolver.resolve)
        normalized, errors = validate_content(schema, payload, partial=False)
        if errors:
            raise CommandError(
                f"Validation failed for {model_cls.__name__}({slug}): {errors}"
            )

        action = "created" if is_missing else "updated"

        if dry_run:
            doc_stats[action] += 1
            self.stdout.write(f"  [DRY RUN: {action.upper()}] {model_cls.__name__}({slug})")
            return

        if is_missing:
            create_kwargs: dict[str, Any] = {
                "slug": slug,
                "title": title,
                "content": normalized,
            }
            if display_order is not None:
                create_kwargs["display_order"] = display_order
            model_cls.objects.create(**create_kwargs)
        else:
            existing.title = title
            existing.content = normalized
            update_fields = ["title", "content", "updated_at"]
            if display_order is not None:
                existing.display_order = display_order
                update_fields.append("display_order")
            existing.save(update_fields=update_fields)

        doc_stats[action] += 1
        self.stdout.write(f"  [{action.upper()}] {model_cls.__name__}({slug})")

    def handle(self, *args, **options):
        dry_run = bool(options["dry_run"])
        overwrite = bool(options["overwrite"])
        skip_remote_media = bool(options["skip_remote_media"])
        source_dir = Path(options["source_dir"]).expanduser()

        resolver = _SeedAssetResolver(
            source_dir=source_dir,
            dry_run=dry_run,
            skip_remote_media=skip_remote_media,
            stderr=self.stderr,
            style=self.style,
        )

        page_stats: dict[str, int] = defaultdict(int)
        product_stats: dict[str, int] = defaultdict(int)

        def _run_seed():
            for slug, title in PAGE_TITLES.items():
                self._process_document(
                    model_cls=PegattoPage,
                    slug=slug,
                    title=title,
                    display_order=None,
                    schema=get_page_schema(slug),
                    payload_builder=build_page_payload,
                    resolver=resolver,
                    overwrite=overwrite,
                    dry_run=dry_run,
                    doc_stats=page_stats,
                )

            for meta in PRODUCT_PAGE_META:
                self._process_document(
                    model_cls=PegattoProductPage,
                    slug=meta["slug"],
                    title=meta["title"],
                    display_order=meta["order"],
                    schema=PRODUCT_PAGE_SCHEMA,
                    payload_builder=build_product_page_payload,
                    resolver=resolver,
                    overwrite=overwrite,
                    dry_run=dry_run,
                    doc_stats=product_stats,
                )

        if dry_run:
            _run_seed()
        else:
            with transaction.atomic():
                _run_seed()

        prefix = "DRY RUN " if dry_run else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefix}seed_pegatto_pages complete (overwrite={overwrite}): "
                f"pages created={page_stats['created']} updated={page_stats['updated']} "
                f"skipped={page_stats['skipped']}; "
                f"products created={product_stats['created']} updated={product_stats['updated']} "
                f"skipped={product_stats['skipped']}; "
                f"media created={resolver.stats['created']} reused={resolver.stats['reused']} "
                f"would_upload={resolver.stats['would_upload']} skipped={resolver.stats['skipped']} "
                f"warnings={resolver.stats['warnings']}."
            )
        )
