"""DRF serializers for foyertech_cms admin blog endpoints."""

from typing import Any
from urllib.parse import urlparse

from django.utils import timezone
from rest_framework import serializers

from foyertech_cms.constants import PRODUCT_LINK_SLUGS, SERVICE_SLUGS
from foyertech_cms.models import (
    FoyertechBlogAuthor,
    FoyertechBlogCategory,
    FoyertechBlogPost,
    FoyertechBlogTag,
)
from foyertech_cms.services.blog_utils import (
    assign_unique_slug,
    format_slug,
    strip_html_to_text,
)
from foyertech_cms.services.media_resolver import serialize_media_ref

_ALLOWED_CTA_KEYS = frozenset(
    {"eyebrow", "heading", "description", "buttonText", "buttonHref"}
)
_MAX_FAQ_ITEMS = 10


def _resolve_model_slug(
    model_cls,
    instance,
    attrs: dict[str, Any],
    fallback_source: str,
    *,
    max_length: int,
    fallback_slug: str,
    errors: dict[str, Any],
) -> None:
    """Validate explicit slug uniqueness or auto-generate a unique slug when omitted/blank."""
    if "slug" in attrs:
        raw_slug = str(attrs.get("slug") or "").strip()
    else:
        raw_slug = (instance.slug if instance is not None else "").strip()

    if raw_slug:
        qs = model_cls.objects.filter(slug=raw_slug)
        if instance is not None:
            qs = qs.exclude(pk=instance.pk)
        if qs.exists():
            errors["slug"] = "An item with this slug already exists."
            return
        attrs["slug"] = raw_slug
    else:
        attrs["slug"] = assign_unique_slug(
            model_cls,
            fallback_source,
            instance=instance,
            max_length=max_length,
            fallback=fallback_slug,
        )


def _validate_safe_url_or_path(
    raw_value: Any, *, allow_relative: bool, field_label: str
) -> str:
    """Validate http(s) URL (with optional safe relative '/' path) and block unsafe schemes."""
    if raw_value is None:
        return ""
    if not isinstance(raw_value, str):
        raise serializers.ValidationError(f"{field_label} must be a string.")
    val = raw_value.strip()
    if not val:
        return ""

    if allow_relative and val.startswith("/"):
        if val.startswith(("//", "/\\")):
            raise serializers.ValidationError(
                f"{field_label} cannot be a protocol-relative URL."
            )
        return val

    parsed = urlparse(val)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        suffix = " or a relative path starting with '/'." if allow_relative else "."
        raise serializers.ValidationError(
            f"{field_label} must be a valid http:// or https:// URL{suffix}"
        )
    return val


def _validate_slug_choice_list(
    value: Any, allowed_slugs: tuple[str, ...], field_label: str
) -> list[str]:
    """Validate a list of allowed string slugs and deduplicate preserving order."""
    if not isinstance(value, list):
        raise serializers.ValidationError(f"{field_label} must be a list of strings.")
    allowed_set = set(allowed_slugs)
    cleaned: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise serializers.ValidationError(
                f"All entries in {field_label} must be strings."
            )
        slug = item.strip()
        if slug not in allowed_set:
            raise serializers.ValidationError(
                f"Unsupported slug '{item}' in {field_label}."
            )
        cleaned.append(slug)
    return list(dict.fromkeys(cleaned))


def _get_post_count(obj) -> int:
    annotated = getattr(obj, "_post_count", None)
    if annotated is not None:
        return int(annotated)
    return obj.posts.count()


class FoyertechBlogCategorySerializer(serializers.ModelSerializer):
    """CRUD serializer for FoyertechBlogCategory with case-insensitive name & slug checks."""

    name = serializers.CharField(
        max_length=120, required=True, allow_blank=False, validators=[]
    )
    slug = serializers.SlugField(
        max_length=140, required=False, allow_blank=True, validators=[]
    )
    post_count = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = FoyertechBlogCategory
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "display_order",
            "post_count",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "post_count", "updated_by", "created_at", "updated_at"]

    def get_post_count(self, obj: FoyertechBlogCategory) -> int:
        return _get_post_count(obj)

    def validate(self, attrs):
        errors: dict[str, Any] = {}
        if "name" in attrs or self.instance is None:
            name = str(attrs.get("name") or "").strip()
            if not name:
                errors["name"] = "Name cannot be blank."
            else:
                qs = FoyertechBlogCategory.objects.filter(name__iexact=name)
                if self.instance is not None:
                    qs = qs.exclude(pk=self.instance.pk)
                if qs.exists():
                    errors["name"] = "A category with this name already exists."
                attrs["name"] = name

        effective_name = attrs.get("name") or (
            self.instance.name if self.instance is not None else ""
        )
        _resolve_model_slug(
            FoyertechBlogCategory,
            self.instance,
            attrs,
            effective_name,
            max_length=140,
            fallback_slug="category",
            errors=errors,
        )
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class FoyertechBlogTagSerializer(serializers.ModelSerializer):
    """CRUD serializer for FoyertechBlogTag preserving plain human-readable labels."""

    name = serializers.CharField(
        max_length=100, required=True, allow_blank=False, validators=[]
    )
    slug = serializers.SlugField(
        max_length=120, required=False, allow_blank=True, validators=[]
    )

    class Meta:
        model = FoyertechBlogTag
        fields = ["id", "name", "slug", "updated_by", "created_at", "updated_at"]
        read_only_fields = ["id", "updated_by", "created_at", "updated_at"]

    def validate(self, attrs):
        errors: dict[str, Any] = {}
        if "name" in attrs or self.instance is None:
            name = str(attrs.get("name") or "").strip()
            if not name or not format_slug(name):
                errors["name"] = "Tag name must contain alphanumeric characters."
            else:
                qs = FoyertechBlogTag.objects.filter(name__iexact=name)
                if self.instance is not None:
                    qs = qs.exclude(pk=self.instance.pk)
                if qs.exists():
                    errors["name"] = "A tag with this name already exists."
                attrs["name"] = name

        if "name" not in errors:
            effective_name = attrs.get("name") or (
                self.instance.name if self.instance is not None else ""
            )
            _resolve_model_slug(
                FoyertechBlogTag,
                self.instance,
                attrs,
                effective_name,
                max_length=120,
                fallback_slug="tag",
                errors=errors,
            )
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class FoyertechBlogAuthorSerializer(serializers.ModelSerializer):
    """CRUD serializer for FoyertechBlogAuthor with resolved avatar and URL validation."""

    name = serializers.CharField(max_length=150, required=True, allow_blank=False)
    slug = serializers.SlugField(
        max_length=160, required=False, allow_blank=True, validators=[]
    )
    email = serializers.EmailField(required=True, validators=[])
    resolved_avatar = serializers.SerializerMethodField(read_only=True)
    post_count = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = FoyertechBlogAuthor
        fields = [
            "id",
            "name",
            "slug",
            "email",
            "role",
            "job_title",
            "credentials",
            "avatar",
            "resolved_avatar",
            "bio",
            "linkedin",
            "post_count",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "resolved_avatar",
            "post_count",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]

    def get_resolved_avatar(self, obj: FoyertechBlogAuthor) -> dict[str, Any] | None:
        if obj.avatar_id and obj.avatar:
            return serialize_media_ref(obj.avatar)
        return None

    def get_post_count(self, obj: FoyertechBlogAuthor) -> int:
        return _get_post_count(obj)

    def validate_name(self, value: str) -> str:
        cleaned = str(value or "").strip()
        if not cleaned:
            raise serializers.ValidationError("Name cannot be blank.")
        return cleaned

    def validate_email(self, value: str) -> str:
        normalized = str(value or "").strip().lower()
        qs = FoyertechBlogAuthor.objects.filter(email__iexact=normalized)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("An author with this email already exists.")
        return normalized

    def validate_linkedin(self, value: str) -> str:
        return _validate_safe_url_or_path(
            value, allow_relative=False, field_label="LinkedIn URL"
        )

    def validate(self, attrs):
        errors: dict[str, Any] = {}
        effective_name = attrs.get("name") or (
            self.instance.name if self.instance is not None else ""
        )
        _resolve_model_slug(
            FoyertechBlogAuthor,
            self.instance,
            attrs,
            effective_name,
            max_length=160,
            fallback_slug="author",
            errors=errors,
        )
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class FoyertechBlogPostSerializer(serializers.ModelSerializer):
    """CRUD serializer for FoyertechBlogPost with publish rules, field guards, and hydration."""

    slug = serializers.SlugField(
        max_length=255, required=False, allow_blank=True, validators=[]
    )
    resolved_media = serializers.SerializerMethodField(read_only=True)
    category_summary = serializers.SerializerMethodField(read_only=True)
    author_summary = serializers.SerializerMethodField(read_only=True)
    tag_summaries = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = FoyertechBlogPost
        fields = [
            "id",
            "title",
            "subtitle",
            "slug",
            "featured_image",
            "excerpt",
            "content_html",
            "word_count",
            "read_time",
            "category",
            "tags",
            "author",
            "related_services",
            "related_products",
            "faq_items",
            "cta",
            "status",
            "published_at",
            "featured",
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
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "word_count",
            "resolved_media",
            "category_summary",
            "author_summary",
            "tag_summaries",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "title": {"required": True, "allow_blank": False},
            "tags": {"required": False},
        }

    def get_resolved_media(self, obj: FoyertechBlogPost) -> dict[str, Any]:
        resolved: dict[str, Any] = {}
        if obj.featured_image_id and obj.featured_image:
            resolved["featured_image"] = serialize_media_ref(obj.featured_image)
        if obj.meta_image_id and obj.meta_image:
            resolved["meta_image"] = serialize_media_ref(obj.meta_image)
        return resolved

    def get_category_summary(self, obj: FoyertechBlogPost) -> dict[str, Any] | None:
        if not obj.category_id or not obj.category:
            return None
        return {
            "id": obj.category.id,
            "name": obj.category.name,
            "slug": obj.category.slug,
        }

    def get_author_summary(self, obj: FoyertechBlogPost) -> dict[str, Any] | None:
        if not obj.author_id or not obj.author:
            return None
        author = obj.author
        avatar_url = author.avatar.url if (author.avatar_id and author.avatar) else None
        return {
            "id": author.id,
            "name": author.name,
            "slug": author.slug,
            "job_title": author.job_title,
            "credentials": author.credentials,
            "avatar_url": avatar_url,
        }

    def get_tag_summaries(self, obj: FoyertechBlogPost) -> list[dict[str, Any]]:
        return [
            {"id": tag.id, "name": tag.name, "slug": tag.slug}
            for tag in obj.tags.all()
        ]

    def validate_related_services(self, value: Any) -> list[str]:
        return _validate_slug_choice_list(value, SERVICE_SLUGS, "related_services")

    def validate_related_products(self, value: Any) -> list[str]:
        return _validate_slug_choice_list(value, PRODUCT_LINK_SLUGS, "related_products")

    def validate_faq_items(self, value: Any) -> list[dict[str, str]]:
        if not isinstance(value, list):
            raise serializers.ValidationError("faq_items must be a list.")
        if len(value) > _MAX_FAQ_ITEMS:
            raise serializers.ValidationError(
                f"faq_items cannot contain more than {_MAX_FAQ_ITEMS} items."
            )
        cleaned: list[dict[str, str]] = []
        for idx, entry in enumerate(value):
            if not isinstance(entry, dict):
                raise serializers.ValidationError(
                    f"FAQ item {idx + 1} must be a JSON object."
                )
            question = entry.get("question")
            answer = entry.get("answer")
            if not isinstance(question, str) or not question.strip():
                raise serializers.ValidationError(
                    f"FAQ item {idx + 1} 'question' must be a non-empty string."
                )
            if not isinstance(answer, str) or not answer.strip():
                raise serializers.ValidationError(
                    f"FAQ item {idx + 1} 'answer' must be a non-empty string."
                )
            cleaned.append(
                {"question": question.strip(), "answer": answer.strip()}
            )
        return cleaned

    def validate_cta(self, value: Any) -> dict[str, str]:
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError("cta must be a JSON object.")
        if not value:
            return {}

        unknown = sorted(set(value.keys()) - _ALLOWED_CTA_KEYS)
        if unknown:
            raise serializers.ValidationError(
                f"Unsupported cta keys: {', '.join(unknown)}."
            )

        cleaned: dict[str, str] = {}
        for key, raw_val in value.items():
            if raw_val is None:
                cleaned[key] = ""
                continue
            if not isinstance(raw_val, str):
                raise serializers.ValidationError(
                    f"CTA field '{key}' must be a string."
                )
            val = raw_val.strip()
            if key == "buttonHref" and val:
                val = _validate_safe_url_or_path(
                    val, allow_relative=True, field_label="cta.buttonHref"
                )
            cleaned[key] = val
        return cleaned

    def validate_canonical_url(self, value: str) -> str:
        return _validate_safe_url_or_path(
            value, allow_relative=True, field_label="canonical_url"
        )

    def validate(self, attrs):
        errors: dict[str, Any] = {}
        effective_title = attrs.get(
            "title", self.instance.title if self.instance is not None else ""
        )
        if not str(effective_title or "").strip():
            errors["title"] = "Title cannot be blank."

        _resolve_model_slug(
            FoyertechBlogPost,
            self.instance,
            attrs,
            str(effective_title or ""),
            max_length=255,
            fallback_slug="post",
            errors=errors,
        )

        effective_status = attrs.get(
            "status", self.instance.status if self.instance is not None else "draft"
        )
        if effective_status == "published":
            effective_excerpt = attrs.get(
                "excerpt", self.instance.excerpt if self.instance is not None else ""
            )
            if not str(effective_excerpt or "").strip():
                errors["excerpt"] = "excerpt is required when publishing a post."

            effective_html = attrs.get(
                "content_html",
                self.instance.content_html if self.instance is not None else "",
            )
            if not strip_html_to_text(str(effective_html or "")):
                errors["content_html"] = (
                    "content_html must contain non-empty text when publishing a post."
                )

            for fk_field in ("category", "author"):
                effective_fk = attrs.get(
                    fk_field,
                    getattr(self.instance, fk_field)
                    if self.instance is not None
                    else None,
                )
                if effective_fk is None:
                    errors[fk_field] = (
                        f"{fk_field} is required when publishing a post."
                    )

            effective_published_at = attrs.get(
                "published_at",
                self.instance.published_at if self.instance is not None else None,
            )
            if effective_published_at is None:
                attrs["published_at"] = timezone.now()

        if errors:
            raise serializers.ValidationError(errors)
        return attrs
