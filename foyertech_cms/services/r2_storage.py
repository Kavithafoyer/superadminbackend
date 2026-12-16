"""Cloudflare R2 upload/delete service with local MEDIA_ROOT dev fallback."""

import os
import re
import uuid
from io import BytesIO
from pathlib import Path

import boto3
from botocore.config import Config
from django.conf import settings
from PIL import Image

from foyertech_cms.constants import MAX_UPLOAD_BYTES

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
R2_IMMUTABLE_CACHE_CONTROL = "public, max-age=31536000, immutable"


def _build_unique_filename(original_filename: str) -> str:
    """Sanitize original_filename and prepend a short random UUID prefix."""
    raw_name = Path(original_filename or "upload").name
    sanitized = _SAFE_FILENAME_RE.sub("_", raw_name).strip("._") or "upload"
    prefix = uuid.uuid4().hex[:12]
    candidate = f"{prefix}-{sanitized}"
    if len(candidate) <= 200:
        return candidate
    stem, ext = os.path.splitext(sanitized)
    max_stem = max(1, 200 - len(prefix) - 1 - len(ext))
    return f"{prefix}-{stem[:max_stem]}{ext}"


def _read_and_validate_bytes(file_obj) -> bytes:
    """Read file_obj bytes while enforcing MAX_UPLOAD_BYTES."""
    reported_size = getattr(file_obj, "size", None)
    if isinstance(reported_size, int) and reported_size > MAX_UPLOAD_BYTES:
        raise ValueError(
            f"Uploaded file exceeds maximum allowed size of {MAX_UPLOAD_BYTES} bytes."
        )

    if hasattr(file_obj, "seek"):
        file_obj.seek(0)
    data = file_obj.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError(
            f"Uploaded file exceeds maximum allowed size of {MAX_UPLOAD_BYTES} bytes."
        )
    return data


def _extract_image_dimensions(
    data: bytes, content_type: str
) -> tuple[int | None, int | None]:
    """Extract (width, height) using Pillow for raster images; None otherwise."""
    mime = (content_type or "").lower()
    if not mime.startswith("image/") or mime == "image/svg+xml":
        return None, None
    try:
        with Image.open(BytesIO(data)) as img:
            width, height = img.size
            return int(width), int(height)
    except Exception:
        return None, None


def _get_r2_client_and_bucket():
    """Return (s3_client, bucket) when FOYERTECH_R2_BUCKET is configured, else (None, '')."""
    bucket = (os.getenv("FOYERTECH_R2_BUCKET") or "").strip()
    if not bucket:
        return None, ""

    access_key = (os.getenv("FOYERTECH_R2_ACCESS_KEY_ID") or "").strip()
    secret_key = (os.getenv("FOYERTECH_R2_SECRET_ACCESS_KEY") or "").strip()
    endpoint = (os.getenv("FOYERTECH_R2_ENDPOINT") or "").strip()

    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name="auto",
        config=Config(s3={"addressing_style": "path"}),
    )
    return client, bucket


def upload_media_file(file_obj, original_filename: str, content_type: str) -> dict:
    """Upload a media file to R2 (or local MEDIA_ROOT/foyertech fallback) and return metadata."""
    data = _read_and_validate_bytes(file_obj)
    mime_type = (content_type or "application/octet-stream").strip()
    unique_filename = _build_unique_filename(original_filename)
    width, height = _extract_image_dimensions(data, mime_type)

    client, bucket = _get_r2_client_and_bucket()
    if client is not None:
        prefix = (os.getenv("FOYERTECH_R2_PREFIX") or "media").strip().strip("/")
        r2_key = f"{prefix}/{unique_filename}" if prefix else unique_filename
        client.put_object(
            Bucket=bucket,
            Key=r2_key,
            Body=data,
            ContentType=mime_type,
            CacheControl=R2_IMMUTABLE_CACHE_CONTROL,
        )
        public_url = (os.getenv("FOYERTECH_R2_PUBLIC_URL") or "").strip().rstrip("/")
        url = f"{public_url}/{r2_key}" if public_url else f"/{r2_key}"
    else:
        target_dir = Path(settings.MEDIA_ROOT) / "foyertech"
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / unique_filename).write_bytes(data)
        r2_key = f"foyertech/{unique_filename}"
        url = f"/media/foyertech/{unique_filename}"

    return {
        "filename": unique_filename,
        "r2_key": r2_key,
        "url": url,
        "mime_type": mime_type,
        "filesize": len(data),
        "width": width,
        "height": height,
    }


def delete_media_file(r2_key: str) -> None:
    """Delete a media object from R2 or local MEDIA_ROOT fallback storage."""
    if not r2_key:
        return

    client, bucket = _get_r2_client_and_bucket()
    if client is not None:
        client.delete_object(Bucket=bucket, Key=r2_key)
        return

    media_root = Path(settings.MEDIA_ROOT).resolve()
    target = (media_root / r2_key).resolve()
    if target != media_root and media_root in target.parents and target.is_file():
        target.unlink(missing_ok=True)
