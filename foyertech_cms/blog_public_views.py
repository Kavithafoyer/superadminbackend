"""Public read-only camelCase API views for foyertech_cms blog content."""

from typing import Any

from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from foyertech_cms.models import (
    FoyertechBlogAuthor,
    FoyertechBlogCategory,
    FoyertechBlogPost,
)
from foyertech_cms.permissions import FoyertechCmsPublicApiKeyPermission
from foyertech_cms.services.media_resolver import serialize_media_ref

_CTA_KEYS = ("eyebrow", "heading", "description", "buttonText", "buttonHref")


def _live_post_q(now, *, prefix: str = "") -> Q:
    """Return the published visibility Q filter for direct or related post queries."""
    status_field = f"{prefix}status"
    published_at_field = f"{prefix}published_at"
    return Q(**{status_field: "published"}) & (
        Q(**{f"{published_at_field}__isnull": True})
        | Q(**{f"{published_at_field}__lte": now})
    )


def _published_posts_queryset(now=None):
    """Return live published blog posts ordered featured-first, then newest."""
    effective_now = now if now is not None else timezone.now()
    return (
        FoyertechBlogPost.objects.filter(_live_post_q(effective_now))
        .select_related(
            "category",
            "author",
            "author__avatar",
            "featured_image",
            "meta_image",
        )
        .prefetch_related("tags")
        .order_by("-featured", "-published_at", "-created_at", "-id")
    )


def _visible_categories_queryset(now=None):
    """Return blog categories that have at least one live published post."""
    effective_now = now if now is not None else timezone.now()
    return (
        FoyertechBlogCategory.objects.annotate(
            post_count=Count(
                "posts",
                filter=_live_post_q(effective_now, prefix="posts__"),
                distinct=True,
            )
        )
        .filter(post_count__gte=1)
        .order_by("display_order", "name", "id")
    )


def _visible_authors_queryset(now=None):
    """Return blog authors that have at least one live published post."""
    effective_now = now if now is not None else timezone.now()
    return (
        FoyertechBlogAuthor.objects.select_related("avatar")
        .annotate(
            post_count=Count(
                "posts",
                filter=_live_post_q(effective_now, prefix="posts__"),
                distinct=True,
            )
        )
        .filter(post_count__gte=1)
        .order_by("name", "id")
    )


def _serialize_media_or_none(media) -> dict[str, Any] | None:
    return serialize_media_ref(media) if media is not None else None


def _serialize_category_item(
    category: FoyertechBlogCategory, *, post_count: int | None = None
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": category.id,
        "name": category.name,
        "slug": category.slug,
        "description": category.description or "",
        "displayOrder": category.display_order,
    }
    if post_count is not None:
        payload["postCount"] = post_count
    return payload


def _serialize_author_profile(
    author: FoyertechBlogAuthor, *, post_count: int | None = None
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": author.id,
        "name": author.name,
        "slug": author.slug,
        "role": author.role or "",
        "jobTitle": author.job_title or "",
        "credentials": author.credentials or "",
        "bio": author.bio or "",
        "linkedin": author.linkedin or "",
        "avatar": _serialize_media_or_none(author.avatar),
    }
    if post_count is not None:
        payload["postCount"] = post_count
    return payload


def _serialize_cta(raw_cta: Any) -> dict[str, str] | None:
    if not isinstance(raw_cta, dict):
        return None
    cta = {
        key: raw_cta[key].strip()
        for key in _CTA_KEYS
        if isinstance(raw_cta.get(key), str) and raw_cta[key].strip()
    }
    return cta or None


def _serialize_faq_items(raw_items: Any) -> list[dict[str, str]]:
    if not isinstance(raw_items, list):
        return []
    return [
        {
            "question": item.get("question", ""),
            "answer": item.get("answer", ""),
        }
        for item in raw_items
        if isinstance(item, dict)
    ]


def serialize_public_blog_post_summary(post: FoyertechBlogPost) -> dict[str, Any]:
    """Serialize a blog post for public list/index cards (without contentHtml/faqItems)."""
    return {
        "id": post.id,
        "title": post.title,
        "subtitle": post.subtitle or "",
        "slug": post.slug,
        "excerpt": post.excerpt or "",
        "featuredImage": _serialize_media_or_none(post.featured_image),
        "category": (
            {
                "id": post.category.id,
                "name": post.category.name,
                "slug": post.category.slug,
            }
            if post.category
            else None
        ),
        "tags": [
            {"id": tag.id, "name": tag.name, "slug": tag.slug}
            for tag in post.tags.all()
        ],
        "author": (
            {
                "id": post.author.id,
                "name": post.author.name,
                "slug": post.author.slug,
                "jobTitle": post.author.job_title or "",
                "credentials": post.author.credentials or "",
                "avatar": _serialize_media_or_none(post.author.avatar),
            }
            if post.author
            else None
        ),
        "wordCount": post.word_count,
        "readTime": post.read_time or "1 min read",
        "relatedServices": list(post.related_services or []),
        "relatedProducts": list(post.related_products or []),
        "featured": bool(post.featured),
        "publishedAt": post.published_at.isoformat() if post.published_at else None,
        "updatedAt": post.updated_at.isoformat() if post.updated_at else None,
    }


def serialize_public_blog_post_detail(post: FoyertechBlogPost) -> dict[str, Any]:
    """Serialize a full public blog post detail payload with SEO, CTA, FAQ, and bio."""
    payload = serialize_public_blog_post_summary(post)
    payload["author"] = _serialize_author_profile(post.author) if post.author else None
    payload["contentHtml"] = post.content_html or ""
    payload["faqItems"] = _serialize_faq_items(post.faq_items)
    payload["cta"] = _serialize_cta(post.cta)
    payload["seo"] = {
        "primaryKeyword": post.primary_keyword or None,
        "secondaryKeywords": [
            s.strip()
            for s in (post.secondary_keywords or "").split(",")
            if s.strip()
        ],
        "canonicalUrl": post.canonical_url or None,
        "metaTitle": post.meta_title or None,
        "metaDescription": post.meta_description or None,
        "metaImage": _serialize_media_or_none(post.meta_image),
    }
    return payload


def _parse_bool_flag(raw: str | None) -> bool | None:
    val = (raw or "").strip().lower()
    if val in {"true", "1"}:
        return True
    if val in {"false", "0"}:
        return False
    return None


def _parse_positive_int(raw: str | None) -> int | None:
    if raw is None:
        return None
    try:
        parsed = int(raw)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


class _PublicBlogAPIView(APIView):
    """Base read-only public blog API view protected by X-Foyertech-CMS-Key."""

    authentication_classes = []
    permission_classes = [FoyertechCmsPublicApiKeyPermission]
    http_method_names = ["get", "head", "options"]


class PublicBlogPostListView(_PublicBlogAPIView):
    """Public list of live published blog posts with taxonomy, relation, and limit filters."""

    def get(self, request, *args, **kwargs):
        queryset = _published_posts_queryset()
        params = request.query_params

        category = (params.get("category") or "").strip()
        if category:
            queryset = queryset.filter(category__slug=category)

        tag = (params.get("tag") or "").strip()
        if tag:
            queryset = queryset.filter(tags__slug=tag).distinct()

        author = (params.get("author") or "").strip()
        if author:
            queryset = queryset.filter(author__slug=author)

        featured = _parse_bool_flag(params.get("featured"))
        if featured is not None:
            queryset = queryset.filter(featured=featured)

        posts = list(queryset)

        service = (params.get("service") or "").strip()
        if service:
            posts = [p for p in posts if service in (p.related_services or [])]

        product = (params.get("product") or "").strip()
        if product:
            posts = [p for p in posts if product in (p.related_products or [])]

        limit = _parse_positive_int(params.get("limit"))
        if limit is not None:
            posts = posts[:limit]

        return Response(
            [serialize_public_blog_post_summary(post) for post in posts],
            status=status.HTTP_200_OK,
        )


class PublicBlogPostDetailView(_PublicBlogAPIView):
    """Public detail of a single live published blog post by slug."""

    def get(self, request, slug, *args, **kwargs):
        post = get_object_or_404(_published_posts_queryset(), slug=slug)
        return Response(
            serialize_public_blog_post_detail(post),
            status=status.HTTP_200_OK,
        )


class PublicBlogCategoryListView(_PublicBlogAPIView):
    """Public list of blog categories with at least one live published post."""

    def get(self, request, *args, **kwargs):
        categories = _visible_categories_queryset()
        return Response(
            [
                _serialize_category_item(category, post_count=category.post_count)
                for category in categories
            ],
            status=status.HTTP_200_OK,
        )


class PublicBlogCategoryDetailView(_PublicBlogAPIView):
    """Public category detail with its live published post summaries."""

    def get(self, request, slug, *args, **kwargs):
        now = timezone.now()
        category = get_object_or_404(_visible_categories_queryset(now=now), slug=slug)
        posts = _published_posts_queryset(now=now).filter(category=category)
        return Response(
            {
                "category": _serialize_category_item(
                    category, post_count=category.post_count
                ),
                "posts": [
                    serialize_public_blog_post_summary(post) for post in posts
                ],
            },
            status=status.HTTP_200_OK,
        )


class PublicBlogAuthorListView(_PublicBlogAPIView):
    """Public list of blog authors with at least one live published post."""

    def get(self, request, *args, **kwargs):
        authors = _visible_authors_queryset()
        return Response(
            [
                _serialize_author_profile(author, post_count=author.post_count)
                for author in authors
            ],
            status=status.HTTP_200_OK,
        )


class PublicBlogAuthorDetailView(_PublicBlogAPIView):
    """Public author detail with their live published post summaries."""

    def get(self, request, slug, *args, **kwargs):
        now = timezone.now()
        author = get_object_or_404(_visible_authors_queryset(now=now), slug=slug)
        posts = _published_posts_queryset(now=now).filter(author=author)
        return Response(
            {
                "author": _serialize_author_profile(
                    author, post_count=author.post_count
                ),
                "posts": [
                    serialize_public_blog_post_summary(post) for post in posts
                ],
            },
            status=status.HTTP_200_OK,
        )
