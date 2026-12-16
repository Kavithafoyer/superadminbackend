"""Idempotent Batch 2 management command for R2 media/video optimization and legal page seeding."""

from __future__ import annotations

import copy
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from PIL import Image, ImageOps

from foyertech_cms.constants import PAGE_TITLES
from foyertech_cms.legal_defaults import LEGAL_PAGE_DEFAULTS
from foyertech_cms.models import FoyertechMedia, FoyertechPage
from foyertech_cms.schemas import get_page_schema, validate_content
from foyertech_cms.services.media_resolver import find_referencing_documents
from foyertech_cms.services.r2_storage import (
    R2_IMMUTABLE_CACHE_CONTROL,
    _build_unique_filename,
    _get_r2_client_and_bucket,
    delete_media_file,
)
from foyertech_cms.services.revalidation import trigger_revalidation


@dataclass(frozen=True)
class ImageOptimizationSpec:
    original_filename: str
    target_filename: str
    max_width: int
    max_height: int
    quality: int
    original_fallback_rel: str
    target_fallback_rel: str


IMAGE_OPTIMIZATION_SPECS: tuple[ImageOptimizationSpec, ...] = (
    ImageOptimizationSpec(
        original_filename="founder.png",
        target_filename="founder.webp",
        max_width=1200,
        max_height=1800,
        quality=82,
        original_fallback_rel="assets/about/founder.png",
        target_fallback_rel="assets/about/founder.webp",
    ),
    ImageOptimizationSpec(
        original_filename="pegatto-suite.png",
        target_filename="pegatto-suite.webp",
        max_width=1672,
        max_height=941,
        quality=82,
        original_fallback_rel="assets/pegatto-suite.png",
        target_fallback_rel="assets/pegatto-suite.webp",
    ),
    ImageOptimizationSpec(
        original_filename="qintra-platform.png",
        target_filename="qintra-platform.webp",
        max_width=1672,
        max_height=941,
        quality=82,
        original_fallback_rel="assets/qintra-platform.png",
        target_fallback_rel="assets/qintra-platform.webp",
    ),
    ImageOptimizationSpec(
        original_filename="1795159167980.jpg",
        target_filename="foyer-chennai-engineering-team.webp",
        max_width=1600,
        max_height=1200,
        quality=80,
        original_fallback_rel="assets/teams/1795159167980.jpg",
        target_fallback_rel="assets/teams/foyer-chennai-engineering-team.webp",
    ),
    ImageOptimizationSpec(
        original_filename="1795159167966.jpg",
        target_filename="foyer-team-collaboration.webp",
        max_width=1600,
        max_height=1200,
        quality=80,
        original_fallback_rel="assets/teams/1795159167966.jpg",
        target_fallback_rel="assets/teams/foyer-team-collaboration.webp",
    ),
    ImageOptimizationSpec(
        original_filename="suite-real-estate.png",
        target_filename="suite-real-estate.webp",
        max_width=1366,
        max_height=768,
        quality=82,
        original_fallback_rel="assets/pegatto/suite-real-estate.png",
        target_fallback_rel="assets/pegatto/suite-real-estate.webp",
    ),
    ImageOptimizationSpec(
        original_filename="suite-retail.png",
        target_filename="suite-retail.webp",
        max_width=1672,
        max_height=941,
        quality=82,
        original_fallback_rel="assets/pegatto/suite-retail.png",
        target_fallback_rel="assets/pegatto/suite-retail.webp",
    ),
    ImageOptimizationSpec(
        original_filename="suite-education.png",
        target_filename="suite-education.webp",
        max_width=1024,
        max_height=1536,
        quality=82,
        original_fallback_rel="assets/pegatto/suite-education.png",
        target_fallback_rel="assets/pegatto/suite-education.webp",
    ),
    ImageOptimizationSpec(
        original_filename="suite-it.png",
        target_filename="suite-it.webp",
        max_width=1145,
        max_height=1374,
        quality=82,
        original_fallback_rel="assets/pegatto/suite-it.png",
        target_fallback_rel="assets/pegatto/suite-it.webp",
    ),
)

HERO_VIDEO_SPEC: dict[str, Any] = {
    "target_filename": "foyerintro-720p.mp4",
    "fallback_rel": "assets/videos/foyerintro.mp4",
    "alt": "Foyer Technology AI and software engineering background video",
    "max_optimized_bytes": 2_500_000,
}

MAX_OPTIMIZED_IMAGE_BYTES = 400_000


def convert_image_to_webp(
    raw_bytes: bytes, max_width: int, max_height: int, quality: int = 82
) -> tuple[bytes, int, int]:
    """Apply EXIF orientation, downscale within bounds without upscaling, and encode as WebP."""
    with Image.open(BytesIO(raw_bytes)) as img:
        transposed = ImageOps.exif_transpose(img)
        if transposed.mode not in ("RGB", "RGBA"):
            has_alpha = "A" in transposed.getbands()
            transposed = transposed.convert("RGBA" if has_alpha else "RGB")
        transposed.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
        out_width, out_height = transposed.size
        buf = BytesIO()
        transposed.save(buf, format="WEBP", quality=quality, method=6)
        return buf.getvalue(), int(out_width), int(out_height)


def _find_ffmpeg(ffmpeg_bin: str | None = None) -> str:
    if ffmpeg_bin:
        return ffmpeg_bin
    found = shutil.which("ffmpeg")
    if found:
        return found
    winget_glob = Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages"
    if winget_glob.exists():
        for candidate in winget_glob.rglob("ffmpeg.exe"):
            return str(candidate)
    raise CommandError("ffmpeg executable not found on PATH or WinGet packages directory.")


def transcode_hero_video(
    input_path: Path, output_path: Path, ffmpeg_bin: str | None = None
) -> None:
    """Transcode hero MP4 to 720p 24fps H.264 faststart with audio stripped and original framing preserved."""
    ffmpeg = _find_ffmpeg(ffmpeg_bin)
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(input_path),
        "-vf",
        "scale='min(1280,iw)':-2",
        "-r",
        "24",
        "-an",
        "-c:v",
        "libx264",
        "-crf",
        "28",
        "-maxrate",
        "1200k",
        "-bufsize",
        "2400k",
        "-preset",
        "slow",
        "-profile:v",
        "high",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(output_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise CommandError(f"ffmpeg failed (exit {proc.returncode}): {proc.stderr[-500:]}")


def _build_r2_key_and_url(filename: str) -> tuple[str, str, str]:
    unique_name = _build_unique_filename(filename)
    prefix = (os.getenv("FOYERTECH_R2_PREFIX") or "media").strip().strip("/")
    r2_key = f"{prefix}/{unique_name}" if prefix else unique_name
    public_url = (os.getenv("FOYERTECH_R2_PUBLIC_URL") or "").strip().rstrip("/")
    url = f"{public_url}/{r2_key}" if public_url else f"/{r2_key}"
    return unique_name, r2_key, url


def _find_media_row(spec: ImageOptimizationSpec) -> FoyertechMedia | None:
    row = FoyertechMedia.objects.filter(filename=spec.original_filename).first()
    if row is not None:
        return row
    row = FoyertechMedia.objects.filter(filename__endswith=spec.original_filename).first()
    if row is not None:
        return row
    row = FoyertechMedia.objects.filter(filename=spec.target_filename).first()
    if row is not None:
        return row
    return FoyertechMedia.objects.filter(filename__endswith=spec.target_filename).first()


def _default_foyertech_public_dir() -> Path:
    repo_parent = Path(__file__).resolve().parents[4]
    return repo_parent / "foyertech" / "public"


class Command(BaseCommand):
    help = (
        "Idempotently optimize the 9 heavy Foyertech R2 images to WebP, upload and link "
        "the optimized 720p hero MP4 to home-page, backfill immutable Cache-Control on R2, "
        "seed legal CMS pages, and trigger Next.js cache revalidation."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview planned media/video/legal updates without writing to DB or R2.",
        )
        parser.add_argument(
            "--foyertech-public-dir",
            default=str(_default_foyertech_public_dir()),
            help="Path to foyertech/public directory for reading/mirroring fallback assets.",
        )
        parser.add_argument(
            "--prune-old-r2",
            action="store_true",
            help="Opt-in: delete superseded R2 object keys after DB commit (default retains them).",
        )
        parser.add_argument(
            "--no-revalidate",
            action="store_true",
            help="Skip triggering Next.js /api/revalidate after DB commit.",
        )

    def handle(self, *args, **options):
        dry_run = bool(options["dry_run"])
        prune_old_r2 = bool(options["prune_old_r2"])
        skip_revalidate = bool(options["no_revalidate"])
        public_dir = Path(options["foyertech_public_dir"])

        client, bucket = _get_r2_client_and_bucket()
        if not dry_run and (client is None or not bucket):
            raise CommandError("FOYERTECH_R2_BUCKET is not configured; cannot upload media to R2.")

        updated_media_ids: set[int] = set()
        reval_tags: set[str] = set()
        old_r2_keys: list[str] = []

        img_updated = 0
        img_skipped = 0
        img_missing = 0

        # 1. Plan / execute the 9 image optimizations
        for spec in IMAGE_OPTIMIZATION_SPECS:
            media = _find_media_row(spec)
            if media is None:
                img_missing += 1
                self.stdout.write(f"  [missing] image:{spec.original_filename}")
                continue

            if media.mime_type == "image/webp" and media.filesize <= MAX_OPTIMIZED_IMAGE_BYTES:
                img_skipped += 1
                self.stdout.write(f"  [unchanged] image:{media.filename} ({media.filesize} B)")
                continue

            if dry_run:
                img_updated += 1
                self.stdout.write(
                    f"  [dry-run] image:{media.filename} ({media.filesize} B) -> {spec.target_filename}"
                )
                continue

            target_local = public_dir / spec.target_fallback_rel
            orig_local = public_dir / spec.original_fallback_rel
            if target_local.is_file() and target_local.stat().st_size <= MAX_OPTIMIZED_IMAGE_BYTES:
                webp_bytes = target_local.read_bytes()
                with Image.open(BytesIO(webp_bytes)) as img:
                    out_w, out_h = img.size
            else:
                if orig_local.is_file():
                    raw_bytes = orig_local.read_bytes()
                else:
                    obj = client.get_object(Bucket=bucket, Key=media.r2_key)
                    raw_bytes = obj["Body"].read()
                webp_bytes, out_w, out_h = convert_image_to_webp(
                    raw_bytes, spec.max_width, spec.max_height, spec.quality
                )
                if public_dir.exists():
                    target_local.parent.mkdir(parents=True, exist_ok=True)
                    target_local.write_bytes(webp_bytes)
                    if orig_local.is_file() and orig_local != target_local:
                        orig_local.unlink(missing_ok=True)

            unique_name, new_r2_key, new_url = _build_r2_key_and_url(spec.target_filename)
            client.put_object(
                Bucket=bucket,
                Key=new_r2_key,
                Body=webp_bytes,
                ContentType="image/webp",
                CacheControl=R2_IMMUTABLE_CACHE_CONTROL,
            )

            old_key = media.r2_key
            with transaction.atomic():
                media.filename = unique_name
                media.r2_key = new_r2_key
                media.url = new_url
                media.mime_type = "image/webp"
                media.filesize = len(webp_bytes)
                media.width = int(out_w)
                media.height = int(out_h)
                media.save(
                    update_fields=[
                        "filename",
                        "r2_key",
                        "url",
                        "mime_type",
                        "filesize",
                        "width",
                        "height",
                        "updated_at",
                    ]
                )

            updated_media_ids.add(media.id)
            if old_key and old_key != new_r2_key:
                old_r2_keys.append(old_key)
            for ref in find_referencing_documents(media.id):
                reval_tags.update(ref.get("tags", []))
            img_updated += 1
            self.stdout.write(
                f"  [updated] image:{spec.original_filename} -> {unique_name} ({len(webp_bytes)} B, {out_w}x{out_h})"
            )

        # 2. Plan / execute hero video upload & home-page.hero.video linkage
        video_action = "unchanged"
        home_page = FoyertechPage.objects.filter(slug="home-page").first()
        if home_page is None:
            video_action = "missing-home-page"
            self.stdout.write("  [missing] page:home-page")
        else:
            hero_dict = (
                copy.deepcopy(home_page.content.get("hero"))
                if isinstance(home_page.content, dict) and isinstance(home_page.content.get("hero"), dict)
                else {}
            )
            current_video_id = hero_dict.get("video")
            existing_video = (
                FoyertechMedia.objects.filter(pk=current_video_id).first()
                if isinstance(current_video_id, int)
                else None
            )
            if (
                existing_video is not None
                and existing_video.mime_type == "video/mp4"
                and existing_video.filesize <= HERO_VIDEO_SPEC["max_optimized_bytes"]
            ):
                video_action = "unchanged"
                self.stdout.write(
                    f"  [unchanged] hero.video:{existing_video.filename} ({existing_video.filesize} B)"
                )
            else:
                local_video = public_dir / HERO_VIDEO_SPEC["fallback_rel"]
                if not local_video.is_file():
                    raise CommandError(f"Hero video source not found at {local_video}")

                if dry_run:
                    video_action = "planned"
                    self.stdout.write(
                        f"  [dry-run] hero.video:{local_video.name} ({local_video.stat().st_size} B) -> {HERO_VIDEO_SPEC['target_filename']}"
                    )
                else:
                    if local_video.stat().st_size <= HERO_VIDEO_SPEC["max_optimized_bytes"]:
                        video_bytes = local_video.read_bytes()
                    else:
                        with tempfile.TemporaryDirectory() as tmp:
                            tmp_out = Path(tmp) / HERO_VIDEO_SPEC["target_filename"]
                            transcode_hero_video(local_video, tmp_out)
                            video_bytes = tmp_out.read_bytes()
                        local_video.write_bytes(video_bytes)

                    unique_name, new_r2_key, new_url = _build_r2_key_and_url(
                        HERO_VIDEO_SPEC["target_filename"]
                    )
                    client.put_object(
                        Bucket=bucket,
                        Key=new_r2_key,
                        Body=video_bytes,
                        ContentType="video/mp4",
                        CacheControl=R2_IMMUTABLE_CACHE_CONTROL,
                    )

                    with transaction.atomic():
                        video_media = FoyertechMedia.objects.create(
                            filename=unique_name,
                            alt=HERO_VIDEO_SPEC["alt"],
                            r2_key=new_r2_key,
                            url=new_url,
                            mime_type="video/mp4",
                            filesize=len(video_bytes),
                            width=None,
                            height=None,
                        )
                        new_content = copy.deepcopy(home_page.content) if isinstance(home_page.content, dict) else {}
                        hero_section = copy.deepcopy(new_content.get("hero")) if isinstance(new_content.get("hero"), dict) else {}
                        hero_section["video"] = video_media.id
                        new_content["hero"] = hero_section
                        errors = validate_content(get_page_schema("home-page"), new_content, partial=True)
                        if errors:
                            raise CommandError(f"home-page schema validation failed: {errors}")
                        home_page.content = new_content
                        home_page.save(update_fields=["content", "updated_at"])

                    updated_media_ids.add(video_media.id)
                    reval_tags.add("global:home-page")
                    video_action = "updated"
                    self.stdout.write(
                        f"  [updated] hero.video -> {unique_name} ({len(video_bytes)} B, id={video_media.id})"
                    )

        # 3. Backfill immutable CacheControl on untouched R2 objects
        backfilled = 0
        if not dry_run:
            for media in FoyertechMedia.objects.exclude(id__in=updated_media_ids):
                if not media.r2_key or not media.url.startswith("https://"):
                    continue
                client.copy_object(
                    Bucket=bucket,
                    Key=media.r2_key,
                    CopySource={"Bucket": bucket, "Key": media.r2_key},
                    MetadataDirective="REPLACE",
                    ContentType=media.mime_type or "application/octet-stream",
                    CacheControl=R2_IMMUTABLE_CACHE_CONTROL,
                )
                backfilled += 1
        else:
            backfilled = FoyertechMedia.objects.filter(url__startswith="https://").count()

        # 4. Seed legal pages (privacy-policy-page, terms-of-service-page) when absent or empty
        legal_seeded = 0
        for slug, default_payload in LEGAL_PAGE_DEFAULTS.items():
            page = FoyertechPage.objects.filter(slug=slug).first()
            needs_seed = page is None or not page.content
            if not needs_seed:
                self.stdout.write(f"  [unchanged] legal:{slug}")
                continue
            if dry_run:
                legal_seeded += 1
                self.stdout.write(f"  [dry-run] legal:{slug} (seed default content)")
                continue
            errors = validate_content(get_page_schema(slug), default_payload)
            if errors:
                raise CommandError(f"Legal page {slug} schema validation failed: {errors}")
            with transaction.atomic():
                FoyertechPage.objects.update_or_create(
                    slug=slug,
                    defaults={
                        "title": PAGE_TITLES[slug],
                        "content": copy.deepcopy(default_payload),
                    },
                )
            reval_tags.add(f"global:{slug}")
            legal_seeded += 1
            self.stdout.write(f"  [seeded] legal:{slug}")

        # 5. Optional opt-in pruning of old R2 keys (retained by default!)
        pruned = 0
        if not dry_run and prune_old_r2:
            for key in old_r2_keys:
                delete_media_file(key)
                pruned += 1

        # 6. Trigger revalidation after DB commit (errors logged, never roll back DB)
        if not dry_run and not skip_revalidate and reval_tags:
            result = trigger_revalidation(sorted(reval_tags))
            if not result.get("triggered"):
                self.stderr.write(
                    f"Warning: Next.js cache revalidation failed ({result.get('error')}); DB updates remain committed."
                )

        mode_label = "Dry-run" if dry_run else "Applied"
        self.stdout.write(
            self.style.SUCCESS(
                f"{mode_label} Batch 2 media/legal optimization: "
                f"images ~{img_updated}/={img_skipped}/!{img_missing}, "
                f"video={video_action}, r2_cache_backfilled={backfilled}, "
                f"legal_seeded={legal_seeded}, pruned_old_r2={pruned}."
            )
        )
