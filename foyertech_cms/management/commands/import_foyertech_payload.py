import copy
import json
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from foyertech_cms.constants import (
    INDUSTRY_SLUGS,
    INDUSTRY_TITLES,
    PAGE_SLUGS,
    PAGE_TITLES,
    SERVICE_SLUGS,
    SERVICE_TITLES,
)
from foyertech_cms.models import (
    FoyertechEmailConfig,
    FoyertechIndustry,
    FoyertechMedia,
    FoyertechPage,
    FoyertechService,
)
from foyertech_cms.schemas import INDUSTRY_SCHEMA, SERVICE_SCHEMA, get_page_schema
from foyertech_cms.schemas.base import iter_top_level_fields
from foyertech_cms.services.crypto import (
    decrypt_secret,
    encrypt_secret,
    is_encrypted_secret,
)


def _coerce_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


def _pick_bool(item: dict[str, Any], snake_key: str, camel_key: str, *, default: bool) -> bool:
    if snake_key in item and item[snake_key] is not None:
        return bool(item[snake_key])
    if camel_key in item and item[camel_key] is not None:
        return bool(item[camel_key])
    return default


def _remap_media_value(value: Any, media_id_map: dict[int, int]) -> int | None:
    """Resolve a legacy scalar ID or depth>=1 media object to the new FoyertechMedia.id."""
    if value is None:
        return None
    raw_id = value.get("id") if isinstance(value, dict) else value
    legacy_id = _coerce_int(raw_id)
    if legacy_id is None:
        return None
    return media_id_map.get(legacy_id)


def _remap_field_in_place(
    field: dict[str, Any],
    container: dict[str, Any],
    key: str,
    media_id_map: dict[int, int],
) -> None:
    if key not in container or container[key] is None:
        return

    value = container[key]
    ftype = field["type"]

    if ftype == "media":
        container[key] = _remap_media_value(value, media_id_map)
        return

    if ftype == "group" and isinstance(value, dict):
        for child in field.get("fields", []):
            _remap_field_in_place(child, value, child["name"], media_id_map)
        return

    if ftype == "array" and isinstance(value, list):
        for item in value:
            if not isinstance(item, dict):
                continue
            for child in field.get("fields", []):
                _remap_field_in_place(child, item, child["name"], media_id_map)


def remap_content_media(
    schema: dict[str, Any],
    content: dict[str, Any],
    media_id_map: dict[int, int],
) -> dict[str, Any]:
    """Return a deep copy of `content` with legacy media references remapped to new IDs."""
    if not isinstance(content, dict):
        return {}
    remapped = copy.deepcopy(content)
    for section in iter_top_level_fields(schema):
        _remap_field_in_place(section, remapped, section["name"], media_id_map)
    return remapped


def _iter_document_entries(raw_docs: Any):
    """Yield `(slug, entry_dict)` tuples from either a slug-keyed dict or a list of dicts."""
    if not raw_docs:
        return
    if isinstance(raw_docs, dict):
        for slug, item in raw_docs.items():
            if not isinstance(item, dict):
                continue
            if "content" in item and isinstance(item["content"], dict):
                yield slug, item
            else:
                yield slug, {"content": item}
        return
    if isinstance(raw_docs, list):
        for item in raw_docs:
            if isinstance(item, dict):
                yield item.get("slug"), item


class Command(BaseCommand):
    help = (
        "Import Payload CMS JSON export into foyertech_cms models, remapping media IDs "
        "and re-encrypting SMTP passwords."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--source-json",
            required=True,
            help="Path to the Payload CMS JSON export file.",
        )
        parser.add_argument(
            "--payload-encryption-key",
            default=None,
            help="Optional encryption key material used to decrypt legacy encrypted SMTP passwords.",
        )

    def _import_media(self, media_items: list[dict[str, Any]]) -> dict[int, int]:
        media_id_map: dict[int, int] = dict(
            FoyertechMedia.objects.filter(legacy_payload_id__isnull=False).values_list(
                "legacy_payload_id", "id"
            )
        )

        for item in media_items:
            if not isinstance(item, dict):
                continue
            legacy_id = _coerce_int(
                item.get("legacy_payload_id")
                if item.get("legacy_payload_id") is not None
                else item.get("id")
            )
            r2_key = (
                item.get("r2_key")
                or item.get("r2Key")
                or item.get("filename")
                or (f"payload/{legacy_id}" if legacy_id is not None else "")
            )
            filename = item.get("filename") or (
                r2_key.rsplit("/", 1)[-1] if r2_key else ""
            )
            alt = item.get("alt") if item.get("alt") is not None else filename
            fields = {
                "legacy_payload_id": legacy_id,
                "r2_key": r2_key,
                "url": item.get("url") or "",
                "filename": filename,
                "alt": alt,
                "mime_type": item.get("mime_type")
                or item.get("mimeType")
                or "application/octet-stream",
                "filesize": _coerce_int(item.get("filesize")) or 0,
                "width": _coerce_int(item.get("width")),
                "height": _coerce_int(item.get("height")),
            }

            media = None
            if legacy_id is not None:
                media = FoyertechMedia.objects.filter(legacy_payload_id=legacy_id).first()
            if media is None and r2_key:
                media = FoyertechMedia.objects.filter(r2_key=r2_key).first()

            if media is None:
                media = FoyertechMedia.objects.create(**fields)
            else:
                for attr, val in fields.items():
                    setattr(media, attr, val)
                media.save()

            if legacy_id is not None:
                media_id_map[legacy_id] = media.id

        return media_id_map

    def _import_documents(
        self,
        raw_docs: Any,
        *,
        doc_type: str,
        model,
        valid_slugs: tuple[str, ...],
        titles: dict[str, str],
        schema_getter,
        media_id_map: dict[int, int],
        ordered: bool,
    ) -> int:
        count = 0
        valid_slug_set = set(valid_slugs)
        default_orders = {slug: idx for idx, slug in enumerate(valid_slugs, start=1)}

        for slug, item in _iter_document_entries(raw_docs):
            if slug not in valid_slug_set:
                self.stderr.write(
                    self.style.WARNING(f"Ignoring unknown {doc_type} slug: {slug!r}")
                )
                continue

            schema = schema_getter(slug)
            remapped_content = remap_content_media(
                schema, item.get("content") or {}, media_id_map
            )
            defaults: dict[str, Any] = {
                "title": item.get("title") or titles[slug],
                "content": remapped_content,
            }
            if ordered:
                order = _coerce_int(
                    item.get("display_order")
                    if item.get("display_order") is not None
                    else item.get("displayOrder")
                )
                defaults["display_order"] = (
                    order if order is not None else default_orders[slug]
                )

            model.objects.update_or_create(slug=slug, defaults=defaults)
            count += 1

        return count

    def _import_email_configs(
        self,
        items: list[dict[str, Any]],
        *,
        payload_encryption_key: str | None,
    ) -> int:
        count = 0
        for item in items:
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            if not name:
                self.stderr.write(
                    self.style.WARNING("Ignoring email_config entry without 'name'.")
                )
                continue

            enc_val = item.get("passwordEncrypted") or item.get("password_encrypted") or ""
            plaintext = item.get("password") or ""
            password_encrypted = ""

            if enc_val:
                if payload_encryption_key:
                    decrypted = decrypt_secret(
                        enc_val, key_material=payload_encryption_key
                    )
                    password_encrypted = encrypt_secret(decrypted)
                elif is_encrypted_secret(enc_val):
                    password_encrypted = enc_val
            elif plaintext:
                password_encrypted = encrypt_secret(plaintext)

            defaults: dict[str, Any] = {
                "purpose": item.get("purpose") or "default",
                "is_active": _pick_bool(item, "is_active", "isActive", default=True),
                "is_default": _pick_bool(item, "is_default", "isDefault", default=False),
                "host": item.get("host") or "",
                "port": _coerce_int(item.get("port")) or 587,
                "secure": _pick_bool(item, "secure", "secure", default=False),
                "user": item.get("user") or "",
                "from_name": (
                    item.get("from_name")
                    if item.get("from_name") is not None
                    else (item.get("fromName") or "")
                ),
                "from_email": item.get("from_email") or item.get("fromEmail") or "",
                "reply_to": (
                    item.get("reply_to")
                    if item.get("reply_to") is not None
                    else (item.get("replyTo") or "")
                ),
            }
            if password_encrypted:
                defaults["password_encrypted"] = password_encrypted

            FoyertechEmailConfig.objects.update_or_create(name=name, defaults=defaults)
            count += 1

        return count

    def handle(self, *args, **options):
        source_path = Path(options["source_json"])
        payload_encryption_key = options.get("payload_encryption_key")

        if not source_path.is_file():
            raise CommandError(f"Source JSON file does not exist: {source_path}")

        try:
            payload = json.loads(source_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CommandError(f"Failed to read source JSON '{source_path}': {exc}") from exc

        if not isinstance(payload, dict):
            raise CommandError("Source JSON root must be a JSON object.")

        with transaction.atomic():
            media_items = payload.get("media") or []
            media_id_map = self._import_media(media_items)

            pages_count = self._import_documents(
                payload.get("pages"),
                doc_type="page",
                model=FoyertechPage,
                valid_slugs=PAGE_SLUGS,
                titles=PAGE_TITLES,
                schema_getter=get_page_schema,
                media_id_map=media_id_map,
                ordered=False,
            )
            services_count = self._import_documents(
                payload.get("services"),
                doc_type="service",
                model=FoyertechService,
                valid_slugs=SERVICE_SLUGS,
                titles=SERVICE_TITLES,
                schema_getter=lambda _slug: SERVICE_SCHEMA,
                media_id_map=media_id_map,
                ordered=True,
            )
            industries_count = self._import_documents(
                payload.get("industries"),
                doc_type="industry",
                model=FoyertechIndustry,
                valid_slugs=INDUSTRY_SLUGS,
                titles=INDUSTRY_TITLES,
                schema_getter=lambda _slug: INDUSTRY_SCHEMA,
                media_id_map=media_id_map,
                ordered=True,
            )
            email_items = payload.get("email_configs") or payload.get("emailConfigs") or []
            emails_count = self._import_email_configs(
                email_items,
                payload_encryption_key=payload_encryption_key,
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Imported Payload JSON: {len(media_items)} media, {pages_count} pages, "
                f"{services_count} services, {industries_count} industries, "
                f"{emails_count} email_configs."
            )
        )
