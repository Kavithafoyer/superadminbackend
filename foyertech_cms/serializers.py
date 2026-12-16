"""DRF serializers for foyertech_cms admin endpoints."""

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import EmailValidator
from rest_framework import serializers

from foyertech_cms.constants import MAX_UPLOAD_BYTES
from foyertech_cms.models import (
    FoyertechEmailConfig,
    FoyertechEmailSettings,
    FoyertechIndustry,
    FoyertechMedia,
    FoyertechPage,
    FoyertechService,
)
from foyertech_cms.schemas import INDUSTRY_SCHEMA, SERVICE_SCHEMA, get_page_schema
from foyertech_cms.schemas.base import validate_content
from foyertech_cms.services.crypto import encrypt_secret
from foyertech_cms.services.media_resolver import (
    build_resolved_media_map,
    collect_media_ids,
)


class FoyertechMediaSerializer(serializers.ModelSerializer):
    """Read serializer for stored FoyertechMedia metadata."""

    class Meta:
        model = FoyertechMedia
        fields = [
            "id",
            "legacy_payload_id",
            "alt",
            "filename",
            "r2_key",
            "url",
            "mime_type",
            "filesize",
            "width",
            "height",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class FoyertechMediaUploadSerializer(serializers.Serializer):
    """Validate multipart media upload payload and enforce MAX_UPLOAD_BYTES."""

    file = serializers.FileField(required=True)
    alt = serializers.CharField(required=True, allow_blank=False, max_length=255)

    def validate_file(self, value):
        size = getattr(value, "size", None)
        if isinstance(size, int) and size > MAX_UPLOAD_BYTES:
            raise serializers.ValidationError(
                f"Uploaded file exceeds maximum allowed size of {MAX_UPLOAD_BYTES} bytes."
            )
        return value


class FoyertechMediaUpdateSerializer(serializers.Serializer):
    """Validate partial metadata updates for FoyertechMedia."""

    alt = serializers.CharField(required=False, allow_blank=False, max_length=255)


class FoyertechEmailConfigSerializer(serializers.ModelSerializer):
    """CRUD serializer for FoyertechEmailConfig that never exposes SMTP passwords."""

    password = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
    )
    has_password = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = FoyertechEmailConfig
        fields = [
            "id",
            "name",
            "purpose",
            "is_active",
            "is_default",
            "host",
            "port",
            "secure",
            "user",
            "password",
            "has_password",
            "from_name",
            "from_email",
            "reply_to",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "has_password",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]

    def get_has_password(self, obj: FoyertechEmailConfig) -> bool:
        return bool(obj.password_encrypted)

    def create(self, validated_data):
        password = validated_data.pop("password", "")
        if password:
            validated_data["password_encrypted"] = encrypt_secret(password)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        if password:
            validated_data["password_encrypted"] = encrypt_secret(password)
        return super().update(instance, validated_data)


class TestEmailSerializer(serializers.Serializer):
    """Validate recipient address for SMTP test-email verification."""

    to = serializers.EmailField(required=True)


_EMAIL_VALIDATOR = EmailValidator()


class FoyertechEmailSettingsSerializer(serializers.ModelSerializer):
    """Singleton serializer for FoyertechEmailSettings notification routing."""

    class Meta:
        model = FoyertechEmailSettings
        fields = [
            "id",
            "enabled",
            "recipient_emails",
            "notify_contact",
            "send_visitor_confirmation",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_by", "created_at", "updated_at"]

    def validate_recipient_emails(self, value: Any) -> list[str]:
        if not isinstance(value, list):
            raise serializers.ValidationError(
                "recipient_emails must be a list of valid email addresses."
            )
        cleaned: list[str] = []
        seen: set[str] = set()
        for entry in value:
            if not isinstance(entry, str):
                raise serializers.ValidationError(
                    "Each entry in recipient_emails must be a valid email address."
                )
            addr = entry.strip().lower()
            try:
                _EMAIL_VALIDATOR(addr)
            except DjangoValidationError as exc:
                raise serializers.ValidationError(
                    f"Invalid recipient email address: '{entry}'."
                ) from exc
            if addr not in seen:
                seen.add(addr)
                cleaned.append(addr)
        return cleaned


class _BaseCmsDocumentDetailSerializer(serializers.ModelSerializer):
    """Shared detail and PUT/PATCH validation serializer for CMS documents."""

    content = serializers.JSONField(required=True)
    resolved_media = serializers.SerializerMethodField(read_only=True)

    def get_schema(self, instance):
        raise NotImplementedError

    def get_resolved_media(self, obj) -> dict:
        schema = self.get_schema(obj)
        media_ids = collect_media_ids(schema, obj.content or {})
        return build_resolved_media_map(media_ids)

    def validate(self, attrs):
        if "content" in attrs:
            schema = self.get_schema(self.instance)
            errors = validate_content(schema, attrs["content"], partial=self.partial)
            if errors:
                raise serializers.ValidationError({"content": errors})
        return attrs

    def update(self, instance, validated_data):
        if "content" in validated_data:
            submitted_content = validated_data.pop("content")
            if self.partial:
                validated_data["content"] = {
                    **(instance.content or {}),
                    **submitted_content,
                }
            else:
                validated_data["content"] = submitted_content
        return super().update(instance, validated_data)


class FoyertechPageListSerializer(serializers.ModelSerializer):
    """Summary serializer for listing the 9 global CMS pages."""

    class Meta:
        model = FoyertechPage
        fields = ["id", "slug", "title", "updated_at", "updated_by"]
        read_only_fields = fields


class FoyertechPageDetailSerializer(_BaseCmsDocumentDetailSerializer):
    """Detail and update serializer for a FoyertechPage global document."""

    class Meta:
        model = FoyertechPage
        fields = [
            "id",
            "slug",
            "title",
            "content",
            "resolved_media",
            "updated_at",
            "updated_by",
        ]
        read_only_fields = ["id", "slug", "resolved_media", "updated_at", "updated_by"]
        extra_kwargs = {"title": {"required": False, "allow_blank": False}}

    def get_schema(self, instance):
        return get_page_schema(instance.slug)


class FoyertechServiceListSerializer(serializers.ModelSerializer):
    """Summary serializer for listing the 6 FoyertechService entries."""

    class Meta:
        model = FoyertechService
        fields = ["id", "slug", "title", "display_order", "updated_at", "updated_by"]
        read_only_fields = fields


class FoyertechServiceDetailSerializer(_BaseCmsDocumentDetailSerializer):
    """Detail and update serializer for a FoyertechService document."""

    class Meta:
        model = FoyertechService
        fields = [
            "id",
            "slug",
            "title",
            "display_order",
            "content",
            "resolved_media",
            "updated_at",
            "updated_by",
        ]
        read_only_fields = [
            "id",
            "slug",
            "display_order",
            "resolved_media",
            "updated_at",
            "updated_by",
        ]
        extra_kwargs = {"title": {"required": False, "allow_blank": False}}

    def get_schema(self, instance):
        return SERVICE_SCHEMA


class FoyertechIndustryListSerializer(serializers.ModelSerializer):
    """Summary serializer for listing the 6 FoyertechIndustry entries."""

    class Meta:
        model = FoyertechIndustry
        fields = ["id", "slug", "title", "display_order", "updated_at", "updated_by"]
        read_only_fields = fields


class FoyertechIndustryDetailSerializer(_BaseCmsDocumentDetailSerializer):
    """Detail and update serializer for a FoyertechIndustry document."""

    class Meta:
        model = FoyertechIndustry
        fields = [
            "id",
            "slug",
            "title",
            "display_order",
            "content",
            "resolved_media",
            "updated_at",
            "updated_by",
        ]
        read_only_fields = [
            "id",
            "slug",
            "display_order",
            "resolved_media",
            "updated_at",
            "updated_by",
        ]
        extra_kwargs = {"title": {"required": False, "allow_blank": False}}

    def get_schema(self, instance):
        return INDUSTRY_SCHEMA


class PublicContactNotifySerializer(serializers.Serializer):
    """Validate public contact-notify payload for admin & visitor email dispatch."""

    fullName = serializers.CharField(required=True, allow_blank=False, max_length=200)
    companyName = serializers.CharField(required=True, allow_blank=False, max_length=255)
    email = serializers.EmailField(required=True, max_length=254)
    phone = serializers.CharField(required=True, allow_blank=False, max_length=50)
    interest = serializers.CharField(required=True, allow_blank=False, max_length=120)
    message = serializers.CharField(required=True, allow_blank=False, max_length=5000)
    timeline = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default="", max_length=120
    )
    pageUrl = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default="", max_length=500
    )
    crmLeadId = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=None, max_length=64
    )
