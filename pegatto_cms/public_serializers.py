"""DRF serializers and public payload mappers for pegatto_cms public APIs."""

from datetime import timezone as dt_timezone
import math
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import EmailValidator
from django.utils import timezone
from rest_framework import serializers

from pegatto_cms.constants import NEWSLETTER_SOURCE_CHOICES
from pegatto_cms.models import (
    PegattoAssessmentTemplate,
    PegattoCategory,
    PegattoComment,
    PegattoLandingPage,
    PegattoPost,
    PegattoProductDemo,
    PegattoTag,
)
from pegatto_cms.serializers import sanitize_comment_text
from pegatto_cms.services.crm_sync import ASSESSMENT_BANDS, VALID_PRODUCT_KEYS
from pegatto_cms.services.indexnow import build_landing_page_url

_EMAIL_VALIDATOR = EmailValidator()
_VALID_NEWSLETTER_SOURCES = {choice[0] for choice in NEWSLETTER_SOURCE_CHOICES}
_MAX_PG_INT32 = 2_147_483_647
_MAX_PG_BIGINT = 9_223_372_036_854_775_807


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _validate_and_normalize_email(value: Any, *, max_length: int = 254) -> str:
    if value is None or isinstance(value, bool):
        raise serializers.ValidationError("Please provide a valid email address.")
    cleaned = str(value).strip()
    if not cleaned or len(cleaned) > max_length:
        raise serializers.ValidationError("Please provide a valid email address.")
    try:
        _EMAIL_VALIDATOR(cleaned)
    except DjangoValidationError as exc:
        raise serializers.ValidationError("Please provide a valid email address.") from exc
    return cleaned.lower()


def _safe_int(value: Any, default: int = 0) -> int:
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, str) and not value.strip():
        return default
    try:
        numeric = float(value)
        if not math.isfinite(numeric):
            return default
        return int(numeric)
    except (TypeError, ValueError, OverflowError):
        return default


def _parse_validated_int32(
    value: Any,
    *,
    field_name: str,
    default: int,
    min_value: int = 0,
    max_value: int = _MAX_PG_INT32,
) -> int:
    if value is None or (isinstance(value, str) and not value.strip()):
        return default
    if isinstance(value, bool):
        raise serializers.ValidationError(
            {field_name: f"{field_name} must be an integer."}
        )
    try:
        numeric = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise serializers.ValidationError(
            {field_name: f"{field_name} must be an integer."}
        ) from exc
    if not math.isfinite(numeric):
        raise serializers.ValidationError(
            {field_name: f"{field_name} must be a finite integer."}
        )
    parsed = int(numeric)
    if parsed < min_value or parsed > max_value:
        raise serializers.ValidationError(
            {
                field_name: (
                    f"{field_name} must be between {min_value} and {max_value}."
                )
            }
        )
    return parsed


def _parse_positive_bigint_id(raw_value: Any, *, field_name: str) -> int | None:
    if raw_value is None or raw_value == "":
        return None
    if isinstance(raw_value, bool):
        raise serializers.ValidationError(f"Invalid {field_name}.")
    try:
        parsed = int(str(raw_value).strip())
    except (TypeError, ValueError, OverflowError) as exc:
        raise serializers.ValidationError(f"Invalid {field_name}.") from exc
    if parsed < 1 or parsed > _MAX_PG_BIGINT:
        raise serializers.ValidationError(f"Invalid {field_name}.")
    return parsed


def _enforce_max_length(
    value: str, max_length: int, field_name: str, errors: dict[str, str]
) -> None:
    if len(value) > max_length:
        errors[field_name] = f"{field_name} cannot exceed {max_length} characters."


def resolve_assessment_band(score: int, raw_band: Any = None) -> str:
    """Resolve assessment band from valid explicit value or score threshold."""
    normalized = _clean_text(raw_band).upper()
    if normalized in ASSESSMENT_BANDS:
        return normalized
    if score >= 8:
        return "WELL CONNECTED"
    if score >= 4:
        return "PARTLY CONNECTED"
    return "MOSTLY MANUAL"


def _format_post_dates(published_at) -> tuple[str, str]:
    if published_at:
        dt = (
            published_at.astimezone(dt_timezone.utc)
            if timezone.is_aware(published_at)
            else published_at
        )
        return f"{dt.strftime('%b')} {dt.day}, {dt.year}", dt.strftime("%Y-%m-%d")
    now_utc = timezone.now().astimezone(dt_timezone.utc)
    return "Recent", now_utc.strftime("%Y-%m-%d")


def _split_csv_keywords(raw: str | None) -> list[str]:
    return [part.strip() for part in (raw or "").split(",") if part.strip()]


def _serialize_post_cta(raw_cta: Any) -> dict[str, Any] | None:
    if not isinstance(raw_cta, dict):
        return None
    if not any(
        raw_cta.get(k) for k in ("badge", "title", "description", "label", "href", "variant")
    ):
        return None
    return {
        "title": raw_cta.get("title") or None,
        "description": raw_cta.get("description") or None,
        "label": raw_cta.get("label") or "",
        "href": raw_cta.get("href") or "",
        "variant": raw_cta.get("variant") or "primary",
        "badge": raw_cta.get("badge") or None,
    }


class PublicBlogPostSerializer(serializers.BaseSerializer):
    """Serialize published PegattoPost into pegatto-website BlogPost camelCase shape."""

    def to_representation(self, instance: PegattoPost) -> dict[str, Any]:
        date_str, date_iso = _format_post_dates(instance.published_at)
        category_name = (
            instance.category.name
            if instance.category and instance.category.name
            else "General"
        )
        author = instance.author
        author_name = author.name if author and author.name else "Pegatto Team"
        featured_img = instance.featured_image
        meta_img = instance.meta_image

        return {
            "id": str(instance.id),
            "slug": instance.slug,
            "title": instance.title,
            "subtitle": instance.subtitle or None,
            "excerpt": instance.excerpt or "",
            "content": instance.content_html or "",
            "category": category_name,
            "tags": [tag.name for tag in instance.tags.all()],
            "author": author_name,
            "authorAvatar": author.avatar.url if author and author.avatar else None,
            "authorRole": (author.job_title or None) if author else None,
            "authorBio": (author.bio or None) if author else None,
            "authorLinkedin": (author.linkedin or None) if author else None,
            "date": date_str,
            "dateIso": date_iso,
            "readTime": instance.read_time or "5 min read",
            "imageSrc": featured_img.url if featured_img else "",
            "imageAlt": (
                featured_img.alt
                if featured_img and featured_img.alt
                else instance.title
            ),
            "featured": bool(instance.featured),
            "mustRead": bool(instance.must_read),
            "trending": bool(instance.trending),
            "views": instance.views or 0,
            "cta": _serialize_post_cta(instance.cta),
            "seo": {
                "metaTitle": instance.meta_title or None,
                "metaDescription": instance.meta_description or None,
                "ogTitle": instance.meta_title or None,
                "ogDescription": instance.meta_description or None,
                "ogImage": meta_img.url if meta_img else None,
                "focusKeyword": instance.primary_keyword or None,
                "secondaryKeywords": _split_csv_keywords(instance.secondary_keywords),
                "canonicalUrl": instance.canonical_url or None,
            },
            "updatedAt": (
                instance.updated_at.isoformat()
                if instance.updated_at
                else timezone.now().isoformat()
            ),
        }


def score_related_posts(
    landing_page: PegattoLandingPage, published_posts, limit: int = 3
) -> list[PegattoPost]:
    """Score published posts by shared tags (+3) and Education category (+1)."""
    lp_tags = {
        tag.name.lower().lstrip("#")
        for tag in landing_page.tags.all()
        if tag.name
    }
    scored: list[tuple[int, PegattoPost]] = []
    for post in published_posts:
        score = 0
        for tag in post.tags.all():
            if tag.name and tag.name.lower().lstrip("#") in lp_tags:
                score += 3
        if (
            post.category
            and post.category.name
            and post.category.name.lower() == "education"
        ):
            score += 1
        scored.append((score, post))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [post for _, post in scored[:limit]]


class PublicLandingPageSerializer(serializers.BaseSerializer):
    """Serialize published PegattoLandingPage into EducationLandingPageData shape."""

    def to_representation(self, instance: PegattoLandingPage) -> dict[str, Any]:
        industry = instance.industry or "pegatto-education"
        canonical_url = instance.canonical_url or build_landing_page_url(
            industry, instance.slug
        )
        paragraphs = [
            p if isinstance(p, str) else str(p.get("text") or "")
            for p in (instance.problem_paragraphs or [])
            if isinstance(p, (str, dict))
        ]
        modules = [
            {
                "name": str(m.get("name") or ""),
                "description": str(m.get("description") or ""),
            }
            for m in (instance.modules or [])
            if isinstance(m, dict)
        ]
        roles = [
            {
                "role": str(r.get("role") or ""),
                "description": str(r.get("description") or ""),
            }
            for r in (instance.roles or [])
            if isinstance(r, dict)
        ]
        faq_items = [
            {
                "question": str(f.get("question") or ""),
                "answer": str(f.get("answer") or ""),
            }
            for f in (instance.faq_items or [])
            if isinstance(f, dict)
        ]

        payload: dict[str, Any] = {
            "slug": instance.slug,
            "industry": industry,
            "canonicalUrl": canonical_url,
            "primaryKeyword": instance.primary_keyword or "",
            "secondaryKeywords": _split_csv_keywords(instance.secondary_keywords),
            "titleTag": instance.meta_title or instance.title or instance.hero_h1 or "",
            "metaDescription": instance.meta_description or instance.hero_description or "",
            "tags": [tag.name for tag in instance.tags.all()],
            "hero": {
                "h1": instance.hero_h1 or "",
                "tagline": instance.hero_tagline or "",
                "description": instance.hero_description or "",
                "primaryCta": {
                    "text": instance.primary_cta_text or "",
                    "href": instance.primary_cta_href or "",
                },
                "secondaryCta": {
                    "text": instance.secondary_cta_text or "",
                    "href": instance.secondary_cta_href or "",
                },
                "heroImageUrl": instance.hero_image.url if instance.hero_image else None,
            },
            "problem": {
                "h2": instance.problem_h2 or "",
                "paragraphs": paragraphs,
                "pullOut": instance.problem_pull_out or None,
            },
            "whatIsInside": {
                "h2": instance.inside_h2 or "",
                "intro": instance.inside_intro or "",
                "insideImageUrl": (
                    instance.inside_image.url if instance.inside_image else None
                ),
                "modules": modules,
            },
            "builtForEveryUser": {
                "h2": instance.roles_h2 or "",
                "rolesImageUrl": (
                    instance.roles_image.url if instance.roles_image else None
                ),
                "roles": roles,
            },
            "faq": {
                "h2": instance.faq_h2 or None,
                "items": faq_items,
            },
            "finalCta": {
                "h2": instance.cta_h2 or "",
                "description": instance.cta_description or "",
                "buttonText": instance.cta_button_text or "",
                "buttonHref": instance.cta_button_href or "",
                "reassurance": instance.cta_reassurance or "",
            },
            "updatedAt": (
                instance.updated_at.isoformat()
                if instance.updated_at
                else timezone.now().isoformat()
            ),
        }

        related_posts = self.context.get("related_posts")
        if related_posts is not None:
            payload["relatedPosts"] = PublicBlogPostSerializer(
                related_posts, many=True
            ).data
        return payload


class PublicProductDemoSerializer(serializers.BaseSerializer):
    """Serialize PegattoProductDemo into ProductDemoItem camelCase shape."""

    def to_representation(self, instance: PegattoProductDemo) -> dict[str, Any]:
        thumbnail_url = instance.thumbnail_url or (
            instance.custom_thumbnail.url if instance.custom_thumbnail else None
        )
        return {
            "id": str(instance.id),
            "title": instance.title or "",
            "slug": instance.slug or "",
            "product": instance.product,
            "videoUrl": instance.video.url if instance.video else "",
            "thumbnailUrl": thumbnail_url,
        }


class PublicCategorySerializer(serializers.ModelSerializer):
    """Public read-only serializer for PegattoCategory."""

    class Meta:
        model = PegattoCategory
        fields = ["id", "name", "slug", "description"]
        read_only_fields = fields


class PublicTagSerializer(serializers.ModelSerializer):
    """Public read-only serializer for PegattoTag."""

    class Meta:
        model = PegattoTag
        fields = ["id", "name", "slug"]
        read_only_fields = fields


class PublicAssessmentTemplateSerializer(serializers.BaseSerializer):
    """Serialize PegattoAssessmentTemplate into public diagnostic questionnaire shape."""

    def to_representation(self, instance: PegattoAssessmentTemplate) -> dict[str, Any]:
        questions = []
        for idx, q in enumerate(instance.questions or []):
            if not isinstance(q, dict):
                continue
            options = [
                {
                    "text": str(opt.get("text") or ""),
                    "score": _safe_int(opt.get("score"), 0),
                }
                for opt in (q.get("options") or [])
                if isinstance(opt, dict)
            ]
            questions.append(
                {
                    "id": q.get("id") or f"{instance.product}-q{idx + 1}",
                    "question": str(q.get("question") or ""),
                    "options": options,
                    "gap": str(q.get("gap") or ""),
                }
            )

        return {
            "id": instance.product,
            "introHeading": instance.intro_heading,
            "introLead": instance.intro_lead,
            "questions": questions,
        }


def serialize_public_comment(
    comment: PegattoComment, *, include_replies_key: bool, parent_id: str | None = None
) -> dict[str, Any]:
    """Serialize a published comment with authorEmail permanently masked to empty string."""
    item: dict[str, Any] = {
        "id": str(comment.id),
        "authorName": comment.commenter_name or "Anonymous",
        "authorEmail": "",
        "content": comment.content or "",
        "createdAt": (
            comment.created_at.isoformat()
            if comment.created_at
            else timezone.now().isoformat()
        ),
        "likesCount": comment.likes_count or 0,
        "isAuthor": bool(comment.is_author),
    }
    if parent_id is not None:
        item["parentId"] = parent_id
    if include_replies_key:
        item["replies"] = []
    return item


def build_public_comment_tree(comments) -> list[dict[str, Any]]:
    """Assemble ordered published comments into nested tree, promoting orphans."""
    top_level: list[dict[str, Any]] = []
    top_level_map: dict[str, dict[str, Any]] = {}
    pending_replies: list[PegattoComment] = []

    for comment in comments:
        if not comment.parent_id:
            item = serialize_public_comment(comment, include_replies_key=True)
            top_level.append(item)
            top_level_map[item["id"]] = item
        else:
            pending_replies.append(comment)

    for reply in pending_replies:
        parent_id_str = str(reply.parent_id)
        parent_item = top_level_map.get(parent_id_str)
        if parent_item is not None:
            parent_item["replies"].append(
                serialize_public_comment(
                    reply, include_replies_key=False, parent_id=parent_id_str
                )
            )
        else:
            top_level.append(
                serialize_public_comment(
                    reply, include_replies_key=True, parent_id=parent_id_str
                )
            )

    return top_level


class PublicCommentCreateSerializer(serializers.Serializer):
    """Validate and sanitize public blog comment submissions."""

    postSlug = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    commenterName = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        default="",
        trim_whitespace=False,
    )
    authorName = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        default="",
        trim_whitespace=False,
    )
    commenterEmail = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        default="",
        trim_whitespace=False,
    )
    authorEmail = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        default="",
        trim_whitespace=False,
    )
    content = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        default="",
        trim_whitespace=False,
    )
    parentId = serializers.JSONField(required=False, allow_null=True, default=None)
    website_url = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        default="",
        trim_whitespace=False,
    )

    def validate(self, attrs):
        errors: dict[str, str] = {}

        raw_name = _clean_text(attrs.get("commenterName")) or _clean_text(
            attrs.get("authorName")
        )
        sanitized_name = sanitize_comment_text(raw_name)
        if len(sanitized_name) < 2 or len(raw_name) > 100 or len(sanitized_name) > 100:
            errors["commenterName"] = "Name must be between 2 and 100 characters."

        raw_email = _clean_text(attrs.get("commenterEmail")) or _clean_text(
            attrs.get("authorEmail")
        )
        try:
            clean_email = _validate_and_normalize_email(raw_email)
        except serializers.ValidationError:
            errors["commenterEmail"] = "Please provide a valid email address."
            clean_email = ""

        raw_content = _clean_text(attrs.get("content"))
        sanitized_content = sanitize_comment_text(raw_content)
        if (
            len(sanitized_content) < 3
            or len(raw_content) > 3000
            or len(sanitized_content) > 3000
        ):
            errors["content"] = "Comment must be between 3 and 3000 characters."

        post_slug = _clean_text(attrs.get("postSlug"))
        if not post_slug:
            errors["postSlug"] = "Missing blog post reference."

        parent_id: int | None = None
        try:
            parent_id = _parse_positive_bigint_id(
                attrs.get("parentId"), field_name="parentId"
            )
        except serializers.ValidationError as exc:
            errors["parentId"] = str(exc.detail[0])

        if errors:
            raise serializers.ValidationError(errors)

        return {
            "post_slug": post_slug,
            "commenter_name": sanitized_name,
            "commenter_email": clean_email,
            "content": sanitized_content,
            "parent_id": parent_id,
        }


class PublicCommentLikeSerializer(serializers.Serializer):
    """Validate like/unlike reaction action."""

    action = serializers.ChoiceField(
        choices=["like", "unlike"], required=False, default="like"
    )


class PublicContactSerializer(serializers.Serializer):
    """Validate public contact and product enquiry submissions."""

    name = serializers.CharField(required=False, allow_blank=True, default="")
    email = serializers.CharField(required=False, allow_blank=True, default="")
    company = serializers.CharField(required=False, allow_blank=True, default="")
    phone = serializers.CharField(required=False, allow_blank=True, allow_null=True, default="")
    countryCode = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    mobileCountryId = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    teamSize = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    interest = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    topic = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    message = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    source = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default="contact_page"
    )
    productKey = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    product = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    pageUrl = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    subscribeToNewsletter = serializers.BooleanField(
        required=False, allow_null=True, default=False
    )

    def validate(self, attrs):
        name = _clean_text(attrs.get("name"))
        company = _clean_text(attrs.get("company"))
        if not name or not company or not _clean_text(attrs.get("email")):
            raise serializers.ValidationError(
                "Name, email, and company are required fields."
            )

        clean_email = _validate_and_normalize_email(attrs.get("email"))
        country_code = _clean_text(attrs.get("countryCode") or attrs.get("mobileCountryId"))
        source = _clean_text(attrs.get("source")) or "contact_page"

        return {
            "name": name,
            "email": clean_email,
            "company": company,
            "phone": _clean_text(attrs.get("phone")),
            "country_code": country_code,
            "mobile_country_id": _clean_text(attrs.get("mobileCountryId")),
            "team_size": _clean_text(attrs.get("teamSize")) or None,
            "interest": _clean_text(attrs.get("interest")),
            "topic": _clean_text(attrs.get("topic")),
            "message": _clean_text(attrs.get("message")),
            "source": source,
            "raw_product": _clean_text(attrs.get("productKey") or attrs.get("product")),
            "page_url": _clean_text(attrs.get("pageUrl")),
            "subscribe_to_newsletter": bool(attrs.get("subscribeToNewsletter")),
        }


class PublicNewsletterSerializer(serializers.Serializer):
    """Validate public newsletter subscription payloads."""

    email = serializers.CharField(required=False, allow_blank=True, default="")
    name = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    source = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default="blog_cta"
    )

    def validate(self, attrs):
        clean_email = _validate_and_normalize_email(attrs.get("email"))
        name = _clean_text(attrs.get("name"))
        if len(name) > 200:
            raise serializers.ValidationError(
                {"name": "name cannot exceed 200 characters."}
            )
        raw_source = _clean_text(attrs.get("source"))
        if not raw_source:
            source = "blog_cta"
        elif raw_source in _VALID_NEWSLETTER_SOURCES:
            source = raw_source
        else:
            source = "other"

        return {
            "email": clean_email,
            "name": name,
            "source": source,
        }


class PublicAssessmentSubmitSerializer(serializers.Serializer):
    """Validate public process readiness assessment submission."""

    fullName = serializers.CharField(required=False, allow_blank=True, default="")
    email = serializers.CharField(required=False, allow_blank=True, default="")
    companyName = serializers.CharField(required=False, allow_blank=True, default="")
    phone = serializers.CharField(required=False, allow_blank=True, default="")
    countryCode = serializers.CharField(required=False, allow_blank=True, default="")
    productKey = serializers.CharField(required=False, allow_blank=True, default="")
    pageUrl = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    score = serializers.JSONField(required=False, default=0)
    maxScore = serializers.JSONField(required=False, default=10)
    band = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    answers = serializers.JSONField(required=False, default=list)
    gapFindings = serializers.JSONField(required=False, default=list)
    strengths = serializers.JSONField(required=False, default=list)

    def validate(self, attrs):
        full_name = _clean_text(attrs.get("fullName"))
        company_name = _clean_text(attrs.get("companyName"))
        phone = _clean_text(attrs.get("phone"))
        country_code = _clean_text(attrs.get("countryCode"))
        product_key = _clean_text(attrs.get("productKey"))
        page_url = _clean_text(attrs.get("pageUrl"))
        raw_email = _clean_text(attrs.get("email"))

        if not all([full_name, raw_email, company_name, phone, country_code, product_key]):
            raise serializers.ValidationError(
                "Full name, email, company, phone, country code, and product are required."
            )

        clean_email = _validate_and_normalize_email(raw_email)
        if product_key not in VALID_PRODUCT_KEYS:
            raise serializers.ValidationError(
                f"Invalid productKey: {product_key}. Must be one of: {', '.join(VALID_PRODUCT_KEYS)}."
            )

        length_errors: dict[str, str] = {}
        _enforce_max_length(full_name, 200, "fullName", length_errors)
        _enforce_max_length(company_name, 255, "companyName", length_errors)
        _enforce_max_length(phone, 50, "phone", length_errors)
        _enforce_max_length(country_code, 16, "countryCode", length_errors)
        _enforce_max_length(page_url, 500, "pageUrl", length_errors)
        if length_errors:
            raise serializers.ValidationError(length_errors)

        numeric_score = _parse_validated_int32(
            attrs.get("score"), field_name="score", default=0
        )
        numeric_max_score = (
            _parse_validated_int32(
                attrs.get("maxScore"), field_name="maxScore", default=10
            )
            or 10
        )
        resolved_band = resolve_assessment_band(numeric_score, attrs.get("band"))

        answers = attrs.get("answers")
        gap_findings = attrs.get("gapFindings")
        strengths = attrs.get("strengths")

        return {
            "full_name": full_name,
            "email": clean_email,
            "company_name": company_name,
            "phone": phone,
            "country_code": country_code,
            "product_key": product_key,
            "page_url": page_url or f"/industries/pegatto-{product_key}",
            "score": numeric_score,
            "max_score": numeric_max_score,
            "band": resolved_band,
            "answers": answers if isinstance(answers, list) else [],
            "gap_findings": gap_findings if isinstance(gap_findings, list) else [],
            "strengths": strengths if isinstance(strengths, list) else [],
        }


class PublicAssessmentBookDemoSerializer(serializers.Serializer):
    """Validate public assessment book-demo request."""

    submissionId = serializers.JSONField(required=False, allow_null=True, default=None)
    leadId = serializers.JSONField(required=False, allow_null=True, default=None)
    name = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    fullName = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    email = serializers.CharField(required=False, allow_blank=True, default="")
    companyName = serializers.CharField(required=False, allow_blank=True, default="")
    phone = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    countryCode = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    productKey = serializers.CharField(required=False, allow_blank=True, default="")
    pageUrl = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    score = serializers.JSONField(required=False, default=None)
    maxScore = serializers.JSONField(required=False, default=None)
    band = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    answers = serializers.JSONField(required=False, default=None)
    gapFindings = serializers.JSONField(required=False, default=None)
    strengths = serializers.JSONField(required=False, default=None)

    def validate(self, attrs):
        raw_email = _clean_text(attrs.get("email"))
        if not raw_email:
            raise serializers.ValidationError("Email is required.")
        clean_email = _validate_and_normalize_email(raw_email)

        company_name = _clean_text(attrs.get("companyName"))
        if not company_name:
            raise serializers.ValidationError("Company name is required.")

        product_key = _clean_text(attrs.get("productKey"))
        if not product_key:
            raise serializers.ValidationError("Product key is required.")
        if product_key not in VALID_PRODUCT_KEYS:
            raise serializers.ValidationError(
                f"Invalid productKey: {product_key}. Must be one of: {', '.join(VALID_PRODUCT_KEYS)}."
            )

        try:
            submission_id = _parse_positive_bigint_id(
                attrs.get("submissionId"), field_name="submissionId"
            )
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"submissionId": str(exc.detail[0])})

        name = _clean_text(attrs.get("name") or attrs.get("fullName"))
        phone = _clean_text(attrs.get("phone"))
        country_code = _clean_text(attrs.get("countryCode"))
        page_url = _clean_text(attrs.get("pageUrl"))

        length_errors: dict[str, str] = {}
        _enforce_max_length(name, 200, "name", length_errors)
        _enforce_max_length(company_name, 255, "companyName", length_errors)
        _enforce_max_length(phone, 50, "phone", length_errors)
        _enforce_max_length(country_code, 16, "countryCode", length_errors)
        _enforce_max_length(page_url, 500, "pageUrl", length_errors)
        if length_errors:
            raise serializers.ValidationError(length_errors)

        raw_score = attrs.get("score")
        raw_max_score = attrs.get("maxScore")

        return {
            "submission_id": submission_id,
            "lead_id": attrs.get("leadId"),
            "name": name,
            "email": clean_email,
            "company_name": company_name,
            "phone": phone,
            "country_code": country_code,
            "product_key": product_key,
            "page_url": page_url,
            "score": (
                _parse_validated_int32(raw_score, field_name="score", default=0)
                if raw_score is not None
                else None
            ),
            "max_score": (
                (
                    _parse_validated_int32(
                        raw_max_score, field_name="maxScore", default=10
                    )
                    or 10
                )
                if raw_max_score is not None
                else None
            ),
            "band": _clean_text(attrs.get("band")),
            "answers": attrs.get("answers") if isinstance(attrs.get("answers"), list) else None,
            "gap_findings": (
                attrs.get("gapFindings")
                if isinstance(attrs.get("gapFindings"), list)
                else None
            ),
            "strengths": (
                attrs.get("strengths")
                if isinstance(attrs.get("strengths"), list)
                else None
            ),
        }


class PublicPartnerRegisterSerializer(serializers.Serializer):
    """Validate partner program registration with strict boolean agreeToContact."""

    name = serializers.CharField(required=False, allow_blank=True, default="")
    email = serializers.CharField(required=False, allow_blank=True, default="")
    phone = serializers.CharField(required=False, allow_blank=True, default="")
    countryCode = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    mobileCountryId = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    partnerType = serializers.CharField(required=False, allow_blank=True, default="")
    company = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    agreeToContact = serializers.JSONField(required=False, default=None)

    def validate(self, attrs):
        name = _clean_text(attrs.get("name"))
        raw_email = _clean_text(attrs.get("email"))
        phone = _clean_text(attrs.get("phone"))
        partner_type = _clean_text(attrs.get("partnerType"))

        if not name or not raw_email or not phone or not partner_type:
            raise serializers.ValidationError(
                "Full name, mobile number, valid email, and partner type are required fields."
            )

        clean_email = _validate_and_normalize_email(raw_email)

        if attrs.get("agreeToContact") is not True:
            raise serializers.ValidationError(
                "You must agree to be contacted regarding the Pegatto Partner Program."
            )

        country_code = (
            _clean_text(attrs.get("countryCode") or attrs.get("mobileCountryId"))
            or "+91"
        )
        company = _clean_text(attrs.get("company"))

        return {
            "name": name,
            "email": clean_email,
            "phone": phone,
            "country_code": country_code,
            "mobile_country_id": _clean_text(attrs.get("mobileCountryId")),
            "partner_type": partner_type,
            "company": company,
        }
