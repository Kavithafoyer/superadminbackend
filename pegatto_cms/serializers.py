"""DRF serializers for pegatto_cms admin endpoints."""

import copy
import re
from typing import Any

from django.core.validators import EmailValidator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers

from pegatto_cms.constants import (
    COMMENT_STATUS_CHOICES,
    CTA_VARIANT_CHOICES,
    LANDING_INDUSTRY_CHOICES,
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
    PegattoPage,
    PegattoPost,
    PegattoProductDemo,
    PegattoProductPage,
    PegattoTag,
)
from pegatto_cms.schemas import PRODUCT_PAGE_SCHEMA, get_page_schema, validate_content
from pegatto_cms.schemas.base import iter_top_level_fields
from pegatto_cms.services.crypto import encrypt_secret
from pegatto_cms.services.lexical_converter import sanitize_html
from pegatto_cms.services.media_resolver import (
    build_media_ref_map_by_ids,
    resolve_content_media_map,
    serialize_media_ref,
)

_VALID_CTA_VARIANTS = {choice[0] for choice in CTA_VARIANT_CHOICES}
_EMAIL_VALIDATOR = EmailValidator()


def build_media_ref_map(*media_objects: PegattoMedia | None) -> dict[str, dict[str, Any]]:
    """Build `{str(media.id): media_ref}` for any non-null PegattoMedia relations."""
    resolved: dict[str, dict[str, Any]] = {}
    for media in media_objects:
        if media is not None and media.pk is not None:
            resolved[str(media.pk)] = serialize_media_ref(media)
    return resolved


def _resolve_unique_slug(
    model_cls,
    instance,
    attrs: dict[str, Any],
    initial_data: Any,
    fallback_title: str,
    is_publishing: bool,
    errors: dict[str, Any],
) -> None:
    """Resolve auto-generated or explicit slug and enforce uniqueness without 500s."""
    slug_provided = "slug" in attrs
    raw_slug = attrs.get("slug") if slug_provided else (instance.slug if instance else "")
    initial_has_blank_slug = (
        isinstance(initial_data, dict)
        and "slug" in initial_data
        and not str(initial_data.get("slug") or "").strip()
    )

    if str(raw_slug or "").strip():
        candidate = str(raw_slug).strip()
    elif initial_has_blank_slug and is_publishing:
        errors["slug"] = "Slug cannot be blank when publishing."
        return
    else:
        candidate = format_slug(fallback_title)
        if not candidate:
            errors["slug"] = "A valid slug could not be generated from the title."
            return

    qs = model_cls.objects.filter(slug=candidate)
    if instance is not None:
        qs = qs.exclude(pk=instance.pk)
    if qs.exists():
        errors["slug"] = "An item with this slug already exists."
        return

    attrs["slug"] = candidate


def _validate_landing_array(
    items: Any,
    field_name: str,
    min_rows: int,
    max_rows: int,
    item_spec: tuple[tuple[str, int], ...],
    enforce_publish_rules: bool,
    errors: dict[str, Any],
) -> list[dict[str, str]]:
    """Validate repeatable JSON object lists on PegattoLandingPage."""
    if items is None:
        normalized_list: list[Any] = []
    elif not isinstance(items, list):
        errors[field_name] = f"{field_name} must be a list."
        return []
    else:
        normalized_list = items

    for idx, entry in enumerate(normalized_list):
        if not isinstance(entry, dict):
            errors[field_name] = f"Item {idx + 1} in {field_name} must be an object."
            return []

    if enforce_publish_rules and not (min_rows <= len(normalized_list) <= max_rows):
        errors[field_name] = (
            f"{field_name} must contain between {min_rows} and {max_rows} items to publish."
        )
        return []

    cleaned: list[dict[str, str]] = []
    for idx, entry in enumerate(normalized_list):
        row: dict[str, str] = {}
        for key, max_len in item_spec:
            raw_val = entry.get(key)
            if raw_val is None:
                text_val = ""
            elif isinstance(raw_val, str):
                text_val = raw_val.strip()
            else:
                errors[field_name] = f"Item {idx + 1} '{key}' must be a string."
                return []

            if enforce_publish_rules:
                if not text_val:
                    errors[field_name] = f"Item {idx + 1} '{key}' cannot be blank."
                    return []
                if len(text_val) > max_len:
                    errors[field_name] = (
                        f"Item {idx + 1} '{key}' cannot exceed {max_len} characters."
                    )
                    return []
            row[key] = text_val
        cleaned.append(row)
    return cleaned


class PegattoMediaSerializer(serializers.ModelSerializer):
    """Read serializer for stored PegattoMedia metadata."""

    class Meta:
        model = PegattoMedia
        fields = [
            "id",
            "alt",
            "caption",
            "notes",
            "category",
            "filename",
            "r2_key",
            "url",
            "mime_type",
            "resource_type",
            "filesize",
            "width",
            "height",
            "legacy_cloudinary_url",
            "legacy_payload_id",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class PegattoMediaUploadSerializer(serializers.Serializer):
    """Validate multipart upload payload for PegattoMedia."""

    file = serializers.FileField(required=True)
    alt = serializers.CharField(required=True, allow_blank=False, max_length=255)
    caption = serializers.CharField(required=False, allow_blank=True, default="", max_length=500)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    category = serializers.PrimaryKeyRelatedField(
        queryset=PegattoCategory.objects.all(),
        required=False,
        allow_null=True,
    )


class PegattoMediaUpdateSerializer(serializers.Serializer):
    """Validate partial metadata updates for PegattoMedia."""

    alt = serializers.CharField(required=False, allow_blank=False, max_length=255)
    caption = serializers.CharField(required=False, allow_blank=True, max_length=500)
    notes = serializers.CharField(required=False, allow_blank=True)
    category = serializers.PrimaryKeyRelatedField(
        queryset=PegattoCategory.objects.all(),
        required=False,
        allow_null=True,
    )


def _validate_unique_normalized_email(
    model_cls,
    instance,
    value: str,
    conflict_message: str,
) -> str:
    """Lowercase/trim an email address and enforce case-insensitive uniqueness."""
    normalized = (value or "").strip().lower()
    qs = model_cls.objects.filter(email__iexact=normalized)
    if instance is not None:
        qs = qs.exclude(pk=instance.pk)
    if qs.exists():
        raise serializers.ValidationError(conflict_message)
    return normalized


def sanitize_comment_text(value: str) -> str:
    """Strip HTML tags and stray angle brackets from comment text and trim whitespace."""
    cleaned = re.sub(r"<[^>]*>", "", value or "")
    cleaned = re.sub(r"[<>]", "", cleaned)
    return cleaned.strip()


class PegattoAuthorSerializer(serializers.ModelSerializer):
    """CRUD serializer for PegattoAuthor with embedded avatar preview."""

    email = serializers.EmailField(required=True, validators=[])
    resolved_media = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = PegattoAuthor
        fields = [
            "id",
            "name",
            "email",
            "role",
            "job_title",
            "avatar",
            "resolved_media",
            "bio",
            "linkedin",
            "legacy_payload_id",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "resolved_media",
            "legacy_payload_id",
            "created_at",
            "updated_at",
        ]

    def get_resolved_media(self, obj: PegattoAuthor) -> dict[str, Any]:
        return build_media_ref_map(obj.avatar)

    def validate_email(self, value: str) -> str:
        return _validate_unique_normalized_email(
            PegattoAuthor,
            self.instance,
            value,
            "An author with this email already exists.",
        )


class PegattoCategorySerializer(serializers.ModelSerializer):
    """CRUD serializer for PegattoCategory with auto-slug and collision validation."""

    name = serializers.CharField(max_length=120, required=True, allow_blank=False, validators=[])
    slug = serializers.SlugField(max_length=140, required=False, allow_blank=True, validators=[])

    class Meta:
        model = PegattoCategory
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "legacy_payload_id",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "legacy_payload_id", "created_at", "updated_at"]

    def validate(self, attrs):
        errors: dict[str, Any] = {}
        if "name" in attrs or self.instance is None:
            name = (attrs.get("name") or "").strip()
            if not name:
                errors["name"] = "Name cannot be blank."
            else:
                qs = PegattoCategory.objects.filter(name=name)
                if self.instance is not None:
                    qs = qs.exclude(pk=self.instance.pk)
                if qs.exists():
                    errors["name"] = "A category with this name already exists."
                attrs["name"] = name

        effective_name = attrs.get("name") or (self.instance.name if self.instance else "")
        _resolve_unique_slug(
            PegattoCategory,
            self.instance,
            attrs,
            getattr(self, "initial_data", {}),
            effective_name,
            is_publishing=False,
            errors=errors,
        )
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class PegattoTagSerializer(serializers.ModelSerializer):
    """CRUD serializer for PegattoTag normalizing `#lowercase` labels."""

    name = serializers.CharField(max_length=100, required=True, allow_blank=False, validators=[])
    slug = serializers.SlugField(max_length=120, required=False, allow_blank=True, validators=[])

    class Meta:
        model = PegattoTag
        fields = ["id", "name", "slug", "legacy_payload_id", "created_at", "updated_at"]
        read_only_fields = ["id", "legacy_payload_id", "created_at", "updated_at"]

    def validate(self, attrs):
        errors: dict[str, Any] = {}
        if "name" in attrs or self.instance is None:
            normalized = normalize_tag_name(attrs.get("name") or "")
            if not normalized:
                errors["name"] = "Tag name must contain alphanumeric characters."
            else:
                qs = PegattoTag.objects.filter(name=normalized)
                if self.instance is not None:
                    qs = qs.exclude(pk=self.instance.pk)
                if qs.exists():
                    errors["name"] = "A tag with this name already exists."
                attrs["name"] = normalized

        if "name" not in errors:
            effective_name = attrs.get("name") or (
                self.instance.name if self.instance else ""
            )
            fallback_slug_source = effective_name.lstrip("#")
            if "slug" in attrs and str(attrs["slug"] or "").strip():
                attrs["slug"] = format_slug(attrs["slug"].lstrip("#"))
            _resolve_unique_slug(
                PegattoTag,
                self.instance,
                attrs,
                getattr(self, "initial_data", {}),
                fallback_slug_source,
                is_publishing=False,
                errors=errors,
            )
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class PegattoPostSerializer(serializers.ModelSerializer):
    """CRUD serializer for PegattoPost with draft/publish rules, sanitization, and hydration."""

    slug = serializers.SlugField(max_length=255, required=False, allow_blank=True, validators=[])
    resolved_media = serializers.SerializerMethodField(read_only=True)
    category_summary = serializers.SerializerMethodField(read_only=True)
    author_summary = serializers.SerializerMethodField(read_only=True)
    tag_summaries = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = PegattoPost
        fields = [
            "id",
            "title",
            "subtitle",
            "slug",
            "featured_image",
            "excerpt",
            "category",
            "tags",
            "author",
            "read_time",
            "content_html",
            "cta",
            "status",
            "published_at",
            "scheduled_at",
            "featured",
            "must_read",
            "trending",
            "views",
            "primary_keyword",
            "secondary_keywords",
            "canonical_url",
            "meta_title",
            "meta_description",
            "meta_image",
            "resolved_media",
            "category_summary",
            "author_summary",
            "tag_summaries",
            "legacy_payload_id",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "views",
            "resolved_media",
            "category_summary",
            "author_summary",
            "tag_summaries",
            "legacy_payload_id",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {"title": {"allow_blank": False}}

    def get_resolved_media(self, obj: PegattoPost) -> dict[str, Any]:
        return build_media_ref_map(obj.featured_image, obj.meta_image)

    def get_category_summary(self, obj: PegattoPost) -> dict[str, Any] | None:
        if not obj.category_id or not obj.category:
            return None
        return {"id": obj.category.id, "name": obj.category.name, "slug": obj.category.slug}

    def get_author_summary(self, obj: PegattoPost) -> dict[str, Any] | None:
        if not obj.author_id or not obj.author:
            return None
        return {"id": obj.author.id, "name": obj.author.name, "email": obj.author.email}

    def get_tag_summaries(self, obj: PegattoPost) -> list[dict[str, Any]]:
        return [{"id": tag.id, "name": tag.name, "slug": tag.slug} for tag in obj.tags.all()]

    def validate_content_html(self, value: str) -> str:
        return sanitize_html(value or "")

    def validate_cta(self, value: Any) -> dict[str, Any]:
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError("CTA must be a JSON object.")
        variant = str(value.get("variant") or "").strip()
        if variant and variant not in _VALID_CTA_VARIANTS:
            raise serializers.ValidationError(f"Unsupported CTA variant '{variant}'.")
        return value

    def validate(self, attrs):
        errors: dict[str, Any] = {}
        effective_status = attrs.get(
            "status", self.instance.status if self.instance else "draft"
        )
        effective_title = attrs.get(
            "title", self.instance.title if self.instance else ""
        )
        if not str(effective_title or "").strip():
            errors["title"] = "Title cannot be blank."

        is_publishing = effective_status == "published"
        _resolve_unique_slug(
            PegattoPost,
            self.instance,
            attrs,
            getattr(self, "initial_data", {}),
            effective_title,
            is_publishing=is_publishing,
            errors=errors,
        )

        if is_publishing:
            for str_field in ("excerpt", "content_html"):
                effective_val = attrs.get(
                    str_field,
                    getattr(self.instance, str_field) if self.instance else "",
                )
                if not str(effective_val or "").strip():
                    errors[str_field] = f"{str_field} is required when publishing a post."

            for fk_field in ("featured_image", "category", "author"):
                effective_fk = attrs.get(
                    fk_field,
                    getattr(self.instance, fk_field) if self.instance else None,
                )
                if effective_fk is None:
                    errors[fk_field] = f"{fk_field} is required when publishing a post."

            effective_published_at = attrs.get(
                "published_at",
                self.instance.published_at if self.instance else None,
            )
            if effective_published_at is None:
                attrs["published_at"] = timezone.now()

        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class PegattoLandingPageSerializer(serializers.ModelSerializer):
    """CRUD serializer for 7-tab PegattoLandingPage with draft/publish rules."""

    slug = serializers.SlugField(max_length=200, required=False, allow_blank=True, validators=[])
    industry = serializers.ChoiceField(choices=LANDING_INDUSTRY_CHOICES, required=True)
    resolved_media = serializers.SerializerMethodField(read_only=True)
    tag_summaries = serializers.SerializerMethodField(read_only=True)

    _PUBLISH_REQUIRED_COPY = (
        ("hero_h1", 140),
        ("hero_description", 600),
        ("problem_h2", 140),
        ("inside_h2", 140),
        ("roles_h2", 120),
        ("cta_h2", 140),
        ("cta_description", 400),
    )
    _PUBLISH_OPTIONAL_LIMITS = (
        ("problem_pull_out", 350),
        ("inside_intro", 600),
    )

    class Meta:
        model = PegattoLandingPage
        fields = [
            "id",
            "title",
            "slug",
            "industry",
            "tags",
            "status",
            "hero_h1",
            "hero_tagline",
            "hero_description",
            "hero_image",
            "primary_cta_text",
            "primary_cta_href",
            "secondary_cta_text",
            "secondary_cta_href",
            "problem_h2",
            "problem_paragraphs",
            "problem_pull_out",
            "inside_h2",
            "inside_intro",
            "inside_image",
            "modules",
            "roles_h2",
            "roles_image",
            "roles",
            "faq_h2",
            "faq_items",
            "cta_h2",
            "cta_description",
            "cta_button_text",
            "cta_button_href",
            "cta_reassurance",
            "primary_keyword",
            "secondary_keywords",
            "canonical_url",
            "meta_title",
            "meta_description",
            "meta_image",
            "resolved_media",
            "tag_summaries",
            "legacy_payload_id",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "resolved_media",
            "tag_summaries",
            "legacy_payload_id",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {"title": {"allow_blank": False, "max_length": 60}}

    def get_resolved_media(self, obj: PegattoLandingPage) -> dict[str, Any]:
        return build_media_ref_map(
            obj.hero_image,
            obj.inside_image,
            obj.roles_image,
            obj.meta_image,
        )

    def get_tag_summaries(self, obj: PegattoLandingPage) -> list[dict[str, Any]]:
        return [{"id": tag.id, "name": tag.name, "slug": tag.slug} for tag in obj.tags.all()]

    def validate(self, attrs):
        errors: dict[str, Any] = {}
        effective_status = attrs.get(
            "status", self.instance.status if self.instance else "draft"
        )
        effective_title = attrs.get(
            "title", self.instance.title if self.instance else ""
        )
        if not str(effective_title or "").strip():
            errors["title"] = "Title cannot be blank."

        is_publishing = effective_status == "published"
        _resolve_unique_slug(
            PegattoLandingPage,
            self.instance,
            attrs,
            getattr(self, "initial_data", {}),
            effective_title,
            is_publishing=is_publishing,
            errors=errors,
        )

        if is_publishing:
            for field_name, max_len in self._PUBLISH_REQUIRED_COPY:
                val = attrs.get(
                    field_name,
                    getattr(self.instance, field_name) if self.instance else "",
                )
                cleaned = str(val or "").strip()
                if not cleaned:
                    errors[field_name] = f"{field_name} is required when publishing."
                elif len(cleaned) > max_len:
                    errors[field_name] = f"{field_name} cannot exceed {max_len} characters."

            for field_name, max_len in self._PUBLISH_OPTIONAL_LIMITS:
                val = attrs.get(
                    field_name,
                    getattr(self.instance, field_name) if self.instance else "",
                )
                if len(str(val or "").strip()) > max_len:
                    errors[field_name] = f"{field_name} cannot exceed {max_len} characters."

        array_specs = (
            ("problem_paragraphs", 1, 3, (("text", 800),)),
            ("modules", 4, 8, (("name", 80), ("description", 500))),
            ("roles", 3, 6, (("role", 60), ("description", 400))),
            ("faq_items", 3, 8, (("question", 150), ("answer", 800))),
        )
        for field_name, min_rows, max_rows, item_spec in array_specs:
            if field_name in attrs or is_publishing:
                raw_items = attrs.get(
                    field_name,
                    getattr(self.instance, field_name) if self.instance else [],
                )
                cleaned_items = _validate_landing_array(
                    raw_items,
                    field_name,
                    min_rows,
                    max_rows,
                    item_spec,
                    enforce_publish_rules=is_publishing,
                    errors=errors,
                )
                if field_name in attrs and field_name not in errors:
                    attrs[field_name] = cleaned_items

        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class PegattoProductDemoSerializer(serializers.ModelSerializer):
    """CRUD serializer for PegattoProductDemo with required video and thumbnail sync."""

    slug = serializers.SlugField(max_length=200, required=False, allow_blank=True, validators=[])
    video = serializers.PrimaryKeyRelatedField(
        queryset=PegattoMedia.objects.all(),
        required=True,
        allow_null=False,
    )
    resolved_media = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = PegattoProductDemo
        fields = [
            "id",
            "title",
            "slug",
            "product",
            "video",
            "custom_thumbnail",
            "thumbnail_url",
            "resolved_media",
            "legacy_payload_id",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "thumbnail_url",
            "resolved_media",
            "legacy_payload_id",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {"title": {"allow_blank": False}}

    def get_resolved_media(self, obj: PegattoProductDemo) -> dict[str, Any]:
        return build_media_ref_map(obj.video, obj.custom_thumbnail)

    def validate(self, attrs):
        errors: dict[str, Any] = {}
        effective_title = attrs.get(
            "title", self.instance.title if self.instance else ""
        )
        if not str(effective_title or "").strip():
            errors["title"] = "Title cannot be blank."

        _resolve_unique_slug(
            PegattoProductDemo,
            self.instance,
            attrs,
            getattr(self, "initial_data", {}),
            effective_title,
            is_publishing=False,
            errors=errors,
        )
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class PegattoAssessmentTemplateSerializer(serializers.ModelSerializer):
    """CRUD serializer for PegattoAssessmentTemplate validating 1-10 scored questions."""

    questions = serializers.JSONField(required=True)

    class Meta:
        model = PegattoAssessmentTemplate
        fields = [
            "id",
            "product",
            "intro_heading",
            "intro_lead",
            "questions",
            "legacy_payload_id",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "legacy_payload_id",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "intro_heading": {"allow_blank": False, "max_length": 100},
            "intro_lead": {"allow_blank": False, "max_length": 250},
        }

    def validate(self, attrs):
        effective_product = attrs.get(
            "product", self.instance.product if self.instance else ""
        )
        if "questions" not in attrs:
            return attrs

        raw_questions = attrs["questions"]
        if not isinstance(raw_questions, list) or not (1 <= len(raw_questions) <= 10):
            raise serializers.ValidationError(
                {"questions": "questions must contain between 1 and 10 items."}
            )

        normalized_questions: list[dict[str, Any]] = []
        for idx, raw_q in enumerate(raw_questions):
            if not isinstance(raw_q, dict):
                raise serializers.ValidationError(
                    {"questions": f"Question {idx + 1} must be an object."}
                )

            q_text = raw_q.get("question")
            if not isinstance(q_text, str) or not q_text.strip() or len(q_text.strip()) > 150:
                raise serializers.ValidationError(
                    {
                        "questions": (
                            f"Question {idx + 1} 'question' must be 1-150 characters."
                        )
                    }
                )

            gap_text = raw_q.get("gap")
            if not isinstance(gap_text, str) or not gap_text.strip() or len(gap_text.strip()) > 400:
                raise serializers.ValidationError(
                    {"questions": f"Question {idx + 1} 'gap' must be 1-400 characters."}
                )

            raw_options = raw_q.get("options")
            if not isinstance(raw_options, list) or not (2 <= len(raw_options) <= 4):
                raise serializers.ValidationError(
                    {
                        "questions": (
                            f"Question {idx + 1} 'options' must contain 2 to 4 items."
                        )
                    }
                )

            normalized_options: list[dict[str, Any]] = []
            for opt_idx, raw_opt in enumerate(raw_options):
                if not isinstance(raw_opt, dict):
                    raise serializers.ValidationError(
                        {
                            "questions": (
                                f"Question {idx + 1} option {opt_idx + 1} must be an object."
                            )
                        }
                    )
                opt_text = raw_opt.get("text")
                if (
                    not isinstance(opt_text, str)
                    or not opt_text.strip()
                    or len(opt_text.strip()) > 120
                ):
                    raise serializers.ValidationError(
                        {
                            "questions": (
                                f"Question {idx + 1} option {opt_idx + 1} 'text' must be 1-120 characters."
                            )
                        }
                    )
                score = raw_opt.get("score")
                if isinstance(score, bool) or not isinstance(score, int) or score not in {0, 1, 2}:
                    raise serializers.ValidationError(
                        {
                            "questions": (
                                f"Question {idx + 1} option {opt_idx + 1} 'score' must be 0, 1, or 2."
                            )
                        }
                    )
                normalized_options.append({"text": opt_text.strip(), "score": score})

            q_id = str(raw_q.get("id") or "").strip() or f"{effective_product}-q{idx + 1}"
            normalized_questions.append(
                {
                    "id": q_id,
                    "question": q_text.strip(),
                    "options": normalized_options,
                    "gap": gap_text.strip(),
                }
            )

        attrs["questions"] = normalized_questions
        return attrs


class PegattoEmailConfigSerializer(serializers.ModelSerializer):
    """CRUD serializer for PegattoEmailConfig that never exposes SMTP passwords."""

    password = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
    )
    has_password = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = PegattoEmailConfig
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

    def get_has_password(self, obj: PegattoEmailConfig) -> bool:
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


class PegattoEmailSettingsSerializer(serializers.ModelSerializer):
    """Singleton serializer for PegattoEmailSettings notification routing."""

    class Meta:
        model = PegattoEmailSettings
        fields = [
            "id",
            "enabled",
            "recipient_emails",
            "notify_contact",
            "notify_product_enquiry",
            "notify_assessment_submission",
            "notify_assessment_demo",
            "notify_newsletter",
            "notify_comments",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_by", "created_at", "updated_at"]

    def validate_recipient_emails(self, value: Any) -> list[str]:
        if not isinstance(value, list) or not value:
            raise serializers.ValidationError(
                "recipient_emails must be a non-empty list of valid email addresses."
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


class PegattoAdminCommentOverviewSerializer(serializers.Serializer):
    """Read-only per-post comment moderation summary for admin overview."""

    id = serializers.IntegerField(read_only=True)
    title = serializers.SerializerMethodField(read_only=True)
    slug = serializers.SerializerMethodField(read_only=True)
    total_comments = serializers.IntegerField(read_only=True)
    pending_comments = serializers.IntegerField(read_only=True)
    published_comments = serializers.IntegerField(read_only=True)
    spam_comments = serializers.IntegerField(read_only=True)
    latest_comment_at = serializers.DateTimeField(read_only=True, allow_null=True)

    def get_title(self, obj: PegattoPost) -> str:
        return obj.title or "Untitled Article"

    def get_slug(self, obj: PegattoPost) -> str:
        return obj.slug or ""


class PegattoAdminCommentSerializer(serializers.ModelSerializer):
    """Admin serializer for PegattoComment including real commenter_email and replies slot."""

    replies = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = PegattoComment
        fields = [
            "id",
            "post",
            "parent",
            "commenter_name",
            "commenter_email",
            "content",
            "status",
            "is_author",
            "likes_count",
            "legacy_payload_id",
            "created_at",
            "updated_at",
            "replies",
        ]
        read_only_fields = fields

    def get_replies(self, obj: PegattoComment) -> list[dict[str, Any]]:
        return []


class PegattoAdminCommentReplySerializer(serializers.Serializer):
    """Validate admin comment reply input and sanitize HTML content."""

    post_id = serializers.IntegerField(required=True)
    parent_id = serializers.IntegerField(required=False, allow_null=True, default=None)
    content = serializers.CharField(
        required=True, allow_blank=False, trim_whitespace=False
    )

    def validate_content(self, value: str) -> str:
        sanitized = sanitize_comment_text(value)
        if len(sanitized) < 2 or len(sanitized) > 3000:
            raise serializers.ValidationError(
                "Reply content must be between 2 and 3000 characters after sanitization."
            )
        return sanitized


class PegattoCommentStatusSerializer(serializers.Serializer):
    """Validate comment moderation status updates."""

    status = serializers.ChoiceField(choices=COMMENT_STATUS_CHOICES, required=True)


class PegattoNewsletterSubscriberSerializer(serializers.ModelSerializer):
    """CRUD serializer for PegattoNewsletterSubscriber with email normalization and unsubscribe timestamps."""

    email = serializers.EmailField(required=True, validators=[])

    class Meta:
        model = PegattoNewsletterSubscriber
        fields = [
            "id",
            "email",
            "name",
            "status",
            "source",
            "unsubscribed_at",
            "legacy_payload_id",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "legacy_payload_id", "created_at", "updated_at"]

    def validate_email(self, value: str) -> str:
        return _validate_unique_normalized_email(
            PegattoNewsletterSubscriber,
            self.instance,
            value,
            "A newsletter subscriber with this email already exists.",
        )

    def validate(self, attrs):
        prev_status = self.instance.status if self.instance is not None else None
        next_status = attrs.get("status", prev_status or "active")

        if next_status == "unsubscribed":
            if prev_status != "unsubscribed":
                if attrs.get("unsubscribed_at") is None:
                    attrs["unsubscribed_at"] = timezone.now()
            elif (
                self.instance is not None
                and self.instance.unsubscribed_at is None
                and attrs.get("unsubscribed_at") is None
            ):
                attrs["unsubscribed_at"] = timezone.now()
        elif next_status == "active":
            if prev_status != "active" or "status" in attrs:
                attrs["unsubscribed_at"] = None

        return attrs


class PegattoAssessmentSubmissionSerializer(serializers.ModelSerializer):
    """Read-only admin serializer for PegattoAssessmentSubmission snapshots and CRM sync state."""

    class Meta:
        model = PegattoAssessmentSubmission
        fields = [
            "id",
            "submitter_name",
            "submitter_email",
            "submitter_company",
            "submitter_phone",
            "country_code",
            "page_url",
            "requested_demo",
            "demo_requested_at",
            "product",
            "score",
            "max_score",
            "band",
            "answers",
            "gap_findings",
            "strengths",
            "crm_sync_status",
            "crm_lead_id",
            "crm_error",
            "legacy_payload_id",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


def _merge_mapping_content(
    fields: list[dict[str, Any]],
    existing: dict[str, Any] | None,
    incoming: dict[str, Any],
) -> dict[str, Any]:
    """Recursively merge schema-validated `group` dicts while replacing arrays/scalars."""
    merged = copy.deepcopy(existing) if isinstance(existing, dict) else {}
    field_by_name = {field["name"]: field for field in fields}
    for key, val in incoming.items():
        field = field_by_name.get(key)
        if field is not None and field.get("type") == "group" and isinstance(val, dict):
            merged[key] = _merge_mapping_content(
                field.get("fields", []),
                merged.get(key),
                val,
            )
        else:
            merged[key] = copy.deepcopy(val)
    return merged


class _BaseSchemaDocumentDetailSerializer(serializers.ModelSerializer):
    """Shared detail and PUT/PATCH validation serializer for schema-backed documents."""

    content = serializers.JSONField(required=True)
    resolved_media = serializers.SerializerMethodField(read_only=True)

    def get_schema(self, instance) -> dict[str, Any]:
        raise NotImplementedError

    def get_resolved_media(self, obj) -> dict[str, dict[str, Any]]:
        return resolve_content_media_map(self.get_schema(obj), obj.content or {})

    def validate(self, attrs):
        if "content" in attrs:
            schema = self.get_schema(self.instance)
            normalized, errors = validate_content(
                schema, attrs["content"], partial=self.partial
            )
            if errors:
                raise serializers.ValidationError({"content": errors})
            if self.partial and self.instance is not None:
                attrs["content"] = _merge_mapping_content(
                    iter_top_level_fields(schema),
                    self.instance.content,
                    normalized,
                )
            else:
                attrs["content"] = normalized
        return attrs


class PegattoPageListSerializer(serializers.ModelSerializer):
    """Summary serializer for listing the 6 global PegattoPage documents."""

    class Meta:
        model = PegattoPage
        fields = ["id", "slug", "title", "updated_at", "updated_by"]
        read_only_fields = fields


class PegattoPageDetailSerializer(_BaseSchemaDocumentDetailSerializer):
    """Detail and update serializer for a PegattoPage global document."""

    class Meta:
        model = PegattoPage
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

    def get_schema(self, instance) -> dict[str, Any]:
        return get_page_schema(instance.slug)


class PegattoProductPageListSerializer(serializers.ModelSerializer):
    """Summary serializer for listing the 5 PegattoProductPage documents."""

    class Meta:
        model = PegattoProductPage
        fields = ["id", "slug", "title", "display_order", "updated_at", "updated_by"]
        read_only_fields = fields


class PegattoProductPageDetailSerializer(_BaseSchemaDocumentDetailSerializer):
    """Detail and update serializer for a PegattoProductPage document."""

    class Meta:
        model = PegattoProductPage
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

    def get_schema(self, instance) -> dict[str, Any]:
        return PRODUCT_PAGE_SCHEMA
