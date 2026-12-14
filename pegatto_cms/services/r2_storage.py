"""Cloudflare R2 upload/delete service for Pegatto CMS with local MEDIA_ROOT fallback."""

import mimetypes
import os
import re
import uuid
from io import BytesIO
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from django.conf import settings
from PIL import Image

from pegatto_cms.constants import MAX_IMAGE_UPLOAD_BYTES, MAX_VIDEO_UPLOAD_BYTES

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg", ".avif"}
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov", ".mkv", ".avi", ".m4v"}
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _detect_resource_type(
    filename: str,
    content_type: str,
    fallback_resource_type: str | None = None,
) -> str:
    """Resolve media resource_type ('image' or 'video') or raise ValueError."""
    mime = (content_type or "").split(";", 1)[0].strip().lower()
    ext = Path(filename or "").suffix.lower()

    if mime.startswith("video/") or ext in VIDEO_EXTENSIONS:
        return "video"
    if mime.startswith("image/") or ext in IMAGE_EXTENSIONS:
        return "image"
    if fallback_resource_type in {"image", "video"} and mime in {
        "",
        "application/octet-stream",
        "binary/octet-stream",
    }:
        return fallback_resource_type
    raise ValueError("Unsupported media type.")


def validate_media_upload(
    filename: str,
    content_type: str,
    size: int,
    enforce_size_limit: bool = True,
    fallback_resource_type: str | None = None,
) -> str:
    """Validate media type and optional size bounds; return 'image' or 'video'."""
    resource_type = _detect_resource_type(
        filename,
        content_type,
        fallback_resource_type=fallback_resource_type,
    )
    if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
        raise ValueError("Uploaded file cannot be empty.")

    if enforce_size_limit:
        if resource_type == "video":
            if size > MAX_VIDEO_UPLOAD_BYTES:
                raise ValueError(
                    f"Video exceeds maximum allowed size of {MAX_VIDEO_UPLOAD_BYTES} bytes."
                )
        elif size > MAX_IMAGE_UPLOAD_BYTES:
            raise ValueError(
                f"Image exceeds maximum allowed size of {MAX_IMAGE_UPLOAD_BYTES} bytes."
            )
    return resource_type


def _sanitize_filename(original_filename: str, max_length: int = 200) -> str:
    """Sanitize a filename to safe characters while preserving its extension."""
    raw_name = Path(original_filename or "upload").name
    sanitized = _SAFE_FILENAME_RE.sub("_", raw_name).strip("._") or "upload"
    if len(sanitized) <= max_length:
        return sanitized
    stem, ext = os.path.splitext(sanitized)
    max_stem = max(1, max_length - len(ext))
    return f"{stem[:max_stem]}{ext}"


def _build_unique_filename(original_filename: str) -> str:
    """Sanitize original_filename and prepend a 12-char random UUID prefix."""
    prefix = uuid.uuid4().hex[:12]
    sanitized = _sanitize_filename(original_filename, max_length=200 - len(prefix) - 1)
    return f"{prefix}-{sanitized}"


def _sanitize_key_hint(key_hint: str) -> str:
    """Sanitize a caller-provided relative object key without path traversal."""
    parts = []
    for segment in str(key_hint).replace("\\", "/").split("/"):
        cleaned = _SAFE_FILENAME_RE.sub("_", segment).strip("._")
        if cleaned and cleaned not in {".", ".."}:
            parts.append(cleaned)
    return "/".join(parts)


def _extract_image_dimensions(
    data: bytes, content_type: str, resource_type: str, filename: str
) -> tuple[int | None, int | None]:
    """Extract (width, height) via Pillow for raster images; (None, None) otherwise."""
    mime = (content_type or "").split(";", 1)[0].strip().lower()
    ext = Path(filename or "").suffix.lower()
    if resource_type != "image" or mime == "image/svg+xml" or ext == ".svg":
        return None, None
    try:
        with Image.open(BytesIO(data)) as img:
            width, height = img.size
            return int(width), int(height)
    except Exception:
        return None, None


def _get_r2_client_and_bucket():
    """Return (s3_client, bucket) when PEGATTO_R2_BUCKET is set, else (None, '')."""
    bucket = (os.getenv("PEGATTO_R2_BUCKET") or "").strip()
    if not bucket:
        return None, ""

    access_key = (
        (os.getenv("PEGATTO_R2_ACCESS_KEY_ID") or "").strip()
        or (os.getenv("FOYERTECH_R2_ACCESS_KEY_ID") or "").strip()
    )
    secret_key = (
        (os.getenv("PEGATTO_R2_SECRET_ACCESS_KEY") or "").strip()
        or (os.getenv("FOYERTECH_R2_SECRET_ACCESS_KEY") or "").strip()
    )
    endpoint = (
        (os.getenv("PEGATTO_R2_ENDPOINT") or "").strip()
        or (os.getenv("FOYERTECH_R2_ENDPOINT") or "").strip()
    )

    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name="auto",
        config=Config(s3={"addressing_style": "path"}),
    )
    return client, bucket


def _resolve_mime_type(filename: str, content_type: str) -> str:
    """Resolve an explicit or guessed MIME type."""
    explicit = (content_type or "").strip()
    if explicit:
        return explicit
    guessed, _ = mimetypes.guess_type(filename or "")
    return guessed or "application/octet-stream"


def _store_media_bytes(
    data: bytes,
    filename: str,
    content_type: str,
    resource_type: str,
    key_hint: str | None = None,
) -> dict:
    """Store validated bytes in R2 or local MEDIA_ROOT/pegatto and return metadata."""
    mime_type = _resolve_mime_type(filename, content_type)
    sanitized_hint = _sanitize_key_hint(key_hint) if key_hint else ""
    if sanitized_hint:
        relative_key = sanitized_hint
        stored_filename = _sanitize_filename(filename)
    else:
        unique_name = _build_unique_filename(filename)
        relative_key = unique_name
        stored_filename = unique_name

    width, height = _extract_image_dimensions(data, mime_type, resource_type, filename)

    client, bucket = _get_r2_client_and_bucket()
    if client is not None:
        prefix = (os.getenv("PEGATTO_R2_PREFIX") or "media").strip().strip("/") or "media"
        r2_key = f"{prefix}/{relative_key}"
        client.put_object(
            Bucket=bucket,
            Key=r2_key,
            Body=data,
            ContentType=mime_type,
        )
        public_url = (os.getenv("PEGATTO_R2_PUBLIC_URL") or "").strip().rstrip("/")
        url = f"{public_url}/{r2_key}" if public_url else f"/{r2_key}"
    else:
        r2_key = f"pegatto/{relative_key}"
        target_path = Path(settings.MEDIA_ROOT) / r2_key
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(data)
        media_url = (getattr(settings, "MEDIA_URL", "/media/") or "/media/").rstrip("/")
        url = f"{media_url}/{r2_key}"

    return {
        "filename": stored_filename,
        "r2_key": r2_key,
        "url": url,
        "mime_type": mime_type,
        "resource_type": resource_type,
        "filesize": len(data),
        "width": width,
        "height": height,
    }


def upload_media_file(file_obj, filename: str, content_type: str) -> dict:
    """Validate and upload a file-like upload object to R2 or local MEDIA_ROOT/pegatto."""
    resource_type = _detect_resource_type(filename, content_type)
    max_bytes = (
        MAX_VIDEO_UPLOAD_BYTES if resource_type == "video" else MAX_IMAGE_UPLOAD_BYTES
    )

    reported_size = getattr(file_obj, "size", None)
    if isinstance(reported_size, int):
        validate_media_upload(filename, content_type, reported_size)

    if hasattr(file_obj, "seek"):
        file_obj.seek(0)
    data = file_obj.read(max_bytes + 1)
    validate_media_upload(filename, content_type, len(data))

    return _store_media_bytes(data, filename, content_type, resource_type)


def upload_bytes_to_r2(
    raw_bytes: bytes,
    filename: str,
    content_type: str,
    key_hint: str | None = None,
    enforce_size_limit: bool = True,
    fallback_resource_type: str | None = None,
) -> dict:
    """Validate and upload raw bytes (with optional deterministic key_hint) to R2/local."""
    if not isinstance(raw_bytes, (bytes, bytearray)):
        raise ValueError("raw_bytes must be bytes.")
    data = bytes(raw_bytes)
    resource_type = validate_media_upload(
        filename,
        content_type,
        len(data),
        enforce_size_limit=enforce_size_limit,
        fallback_resource_type=fallback_resource_type,
    )
    return _store_media_bytes(
        data,
        filename,
        content_type,
        resource_type,
        key_hint=key_hint,
    )


def delete_media_file(r2_key: str) -> None:
    """Delete a media object from R2 or local MEDIA_ROOT storage, ignoring missing files."""
    if not r2_key:
        return

    client, bucket = _get_r2_client_and_bucket()
    if client is not None:
        try:
            client.delete_object(Bucket=bucket, Key=r2_key)
        except ClientError as exc:
            err_code = str(exc.response.get("Error", {}).get("Code", ""))
            if err_code in {"NoSuchKey", "404", "NotFound"}:
                return
            raise
        return

    media_root = Path(settings.MEDIA_ROOT).resolve()
    target = (media_root / r2_key).resolve()
    if target != media_root and media_root in target.parents and target.is_file():
        target.unlink(missing_ok=True)
