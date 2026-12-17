"""Admin API views for foyertech_cms blog categories, tags, authors, and posts."""

import logging

from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework_simplejwt.authentication import JWTAuthentication

from CRM.pagination import FlexiblePageNumberPagination
from foyertech_cms.blog_serializers import (
    FoyertechBlogAuthorSerializer,
    FoyertechBlogCategorySerializer,
    FoyertechBlogPostSerializer,
    FoyertechBlogTagSerializer,
)
from foyertech_cms.models import (
    FoyertechBlogAuthor,
    FoyertechBlogCategory,
    FoyertechBlogPost,
    FoyertechBlogTag,
)
from foyertech_cms.permissions import FoyertechCmsAdminPermission
from foyertech_cms.services.indexnow import build_blog_post_url, ping_indexnow
from foyertech_cms.services.revalidation import trigger_revalidation

logger = logging.getLogger(__name__)


def _safe_trigger_revalidation(tags: list[str]) -> dict:
    """Invoke trigger_revalidation safely so webhook errors never abort a write."""
    deduped = list(dict.fromkeys(tag for tag in (tags or []) if tag))
    if not deduped:
        return {"triggered": False, "tags": [], "error": None}
    try:
        return trigger_revalidation(deduped)
    except Exception as exc:
        logger.warning("Foyertech blog revalidation failed unexpectedly: %s", exc)
        return {"triggered": False, "tags": deduped, "error": str(exc)}


def _safe_ping_indexnow(url: str) -> dict:
    """Invoke ping_indexnow safely so IndexNow failures never abort a publish."""
    if not url:
        return {"pinged": False, "url": None, "error": None}
    try:
        return ping_indexnow(url)
    except Exception as exc:
        logger.warning("Foyertech blog IndexNow ping failed unexpectedly: %s", exc)
        return {"pinged": False, "url": url, "error": str(exc)}


def _parse_bool_param(raw: str | None) -> bool | None:
    val = (raw or "").strip().lower()
    if val in {"true", "1", "yes"}:
        return True
    if val in {"false", "0", "no"}:
        return False
    return None


def _published_post_tags_for_relation(related_posts) -> list[str]:
    return [
        f"collection:blog:{slug}"
        for slug in related_posts.filter(status="published")
        .order_by("id")
        .values_list("slug", flat=True)
    ]


class _BlogAdminAuthMixin:
    """Shared JWT + SuperAdmin non-partner permission mixin."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [FoyertechCmsAdminPermission]


class _BlogRevalidationHooksMixin:
    """Shared revalidation, audit user, delete guard, and optional IndexNow hooks."""

    track_created_by = False
    track_updated_by = True
    protect_linked_posts = False
    delete_guard_label = "item"

    def capture_prev_state(self, instance) -> dict:
        return {}

    def get_revalidation_tags(
        self, instance, prev_state: dict | None = None
    ) -> list[str]:
        return []

    def maybe_ping_indexnow(
        self, instance, prev_state: dict | None = None
    ) -> dict | None:
        return None

    def get_base_queryset(self):
        return super().get_queryset()

    def _build_write_response(
        self, instance, status_code: int, prev_state: dict | None = None
    ) -> Response:
        revalidation = _safe_trigger_revalidation(
            self.get_revalidation_tags(instance, prev_state=prev_state)
        )
        indexnow = self.maybe_ping_indexnow(instance, prev_state=prev_state)
        fresh = self.get_base_queryset().get(pk=instance.pk)
        data = self.get_serializer(fresh).data
        data["revalidation"] = revalidation
        if indexnow is not None:
            data["indexnow"] = indexnow
        return Response(data, status=status_code)


class _BlogRevalidatingListCreateView(
    _BlogAdminAuthMixin, _BlogRevalidationHooksMixin, generics.ListCreateAPIView
):
    """List/create view firing scoped revalidation (and optional IndexNow) on create."""

    def get_queryset(self):
        return self.get_base_queryset()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        save_kwargs: dict = {}
        if self.track_created_by:
            save_kwargs["created_by"] = request.user
        if self.track_updated_by:
            save_kwargs["updated_by"] = request.user
        instance = serializer.save(**save_kwargs)
        return self._build_write_response(instance, status.HTTP_201_CREATED)


class _BlogRevalidatingDetailView(
    _BlogAdminAuthMixin,
    _BlogRevalidationHooksMixin,
    generics.RetrieveUpdateDestroyAPIView,
):
    """Retrieve/update/delete view with optional 409 guard and scoped revalidation."""

    def get_queryset(self):
        return self.get_base_queryset()

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        prev_state = self.capture_prev_state(instance)
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        save_kwargs = {"updated_by": request.user} if self.track_updated_by else {}
        updated = serializer.save(**save_kwargs)
        return self._build_write_response(
            updated, status.HTTP_200_OK, prev_state=prev_state
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if self.protect_linked_posts and instance.posts.exists():
            post_count = instance.posts.count()
            return Response(
                {
                    "detail": (
                        f"Cannot delete {self.delete_guard_label} with {post_count} associated post(s)."
                    ),
                    "post_count": post_count,
                },
                status=status.HTTP_409_CONFLICT,
            )
        tags = self.get_revalidation_tags(instance)
        instance.delete()
        _safe_trigger_revalidation(tags)
        return Response(status=status.HTTP_204_NO_CONTENT)


class _BlogCategoryHooksMixin:
    serializer_class = FoyertechBlogCategorySerializer
    protect_linked_posts = True
    delete_guard_label = "category"

    def get_base_queryset(self):
        return FoyertechBlogCategory.objects.annotate(
            _post_count=Count("posts")
        ).order_by("display_order", "name", "id")

    def capture_prev_state(self, instance: FoyertechBlogCategory) -> dict:
        return {"slug": instance.slug}

    def get_revalidation_tags(
        self, instance: FoyertechBlogCategory, prev_state: dict | None = None
    ) -> list[str]:
        tags = [
            "collection:blog",
            "collection:blog:categories",
            f"collection:blog:category:{instance.slug}",
        ]
        old_slug = (prev_state or {}).get("slug")
        if old_slug and old_slug != instance.slug:
            tags.append(f"collection:blog:category:{old_slug}")
        tags.extend(_published_post_tags_for_relation(instance.posts))
        return tags


class BlogCategoryListCreateView(
    _BlogCategoryHooksMixin, _BlogRevalidatingListCreateView
):
    """Unpaginated list/create view for FoyertechBlogCategory."""

    pagination_class = None


class BlogCategoryDetailView(_BlogCategoryHooksMixin, _BlogRevalidatingDetailView):
    """Retrieve, update, or 409-guarded delete for FoyertechBlogCategory."""


class _BlogTagHooksMixin:
    serializer_class = FoyertechBlogTagSerializer

    def get_base_queryset(self):
        return FoyertechBlogTag.objects.all().order_by("name", "id")

    def get_revalidation_tags(
        self, instance: FoyertechBlogTag, prev_state: dict | None = None
    ) -> list[str]:
        return [
            "collection:blog",
            *_published_post_tags_for_relation(instance.posts),
        ]


class BlogTagListCreateView(_BlogTagHooksMixin, _BlogRevalidatingListCreateView):
    """Unpaginated list/create view for FoyertechBlogTag with ?search= filter."""

    pagination_class = None

    def get_queryset(self):
        queryset = self.get_base_queryset()
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(slug__icontains=search)
            )
        return queryset


class BlogTagDetailView(_BlogTagHooksMixin, _BlogRevalidatingDetailView):
    """Retrieve, update, or delete a FoyertechBlogTag."""


class _BlogAuthorHooksMixin:
    serializer_class = FoyertechBlogAuthorSerializer
    track_created_by = True
    protect_linked_posts = True
    delete_guard_label = "author"

    def get_base_queryset(self):
        return (
            FoyertechBlogAuthor.objects.select_related("avatar")
            .annotate(_post_count=Count("posts"))
            .order_by("name", "id")
        )

    def capture_prev_state(self, instance: FoyertechBlogAuthor) -> dict:
        return {"slug": instance.slug}

    def get_revalidation_tags(
        self, instance: FoyertechBlogAuthor, prev_state: dict | None = None
    ) -> list[str]:
        tags = [
            "collection:blog",
            "collection:blog:authors",
            f"collection:blog:author:{instance.slug}",
        ]
        old_slug = (prev_state or {}).get("slug")
        if old_slug and old_slug != instance.slug:
            tags.append(f"collection:blog:author:{old_slug}")
        tags.extend(_published_post_tags_for_relation(instance.posts))
        return tags


class BlogAuthorListCreateView(_BlogAuthorHooksMixin, _BlogRevalidatingListCreateView):
    """Unpaginated list/create view for FoyertechBlogAuthor."""

    pagination_class = None


class BlogAuthorDetailView(_BlogAuthorHooksMixin, _BlogRevalidatingDetailView):
    """Retrieve, update, or 409-guarded delete for FoyertechBlogAuthor."""


class _BlogPostHooksMixin:
    serializer_class = FoyertechBlogPostSerializer
    track_created_by = True

    def get_base_queryset(self):
        return (
            FoyertechBlogPost.objects.select_related(
                "featured_image",
                "meta_image",
                "category",
                "author",
                "author__avatar",
            )
            .prefetch_related("tags")
            .order_by("-updated_at", "-id")
        )

    def capture_prev_state(self, instance: FoyertechBlogPost) -> dict:
        return {
            "slug": instance.slug,
            "status": instance.status,
            "category_slug": (
                instance.category.slug
                if instance.category_id and instance.category
                else None
            ),
            "author_slug": (
                instance.author.slug if instance.author_id and instance.author else None
            ),
        }

    def get_revalidation_tags(
        self, instance: FoyertechBlogPost, prev_state: dict | None = None
    ) -> list[str]:
        tags = [
            "collection:blog",
            f"collection:blog:{instance.slug}",
            "collection:blog:categories",
            "collection:blog:authors",
        ]
        cur_cat_slug = (
            instance.category.slug
            if instance.category_id and instance.category
            else None
        )
        cur_auth_slug = (
            instance.author.slug if instance.author_id and instance.author else None
        )
        if cur_cat_slug:
            tags.append(f"collection:blog:category:{cur_cat_slug}")
        if cur_auth_slug:
            tags.append(f"collection:blog:author:{cur_auth_slug}")

        if prev_state:
            old_slug = prev_state.get("slug")
            if old_slug and old_slug != instance.slug:
                tags.append(f"collection:blog:{old_slug}")
            old_cat_slug = prev_state.get("category_slug")
            if old_cat_slug and old_cat_slug != cur_cat_slug:
                tags.append(f"collection:blog:category:{old_cat_slug}")
            old_auth_slug = prev_state.get("author_slug")
            if old_auth_slug and old_auth_slug != cur_auth_slug:
                tags.append(f"collection:blog:author:{old_auth_slug}")
        return tags

    def maybe_ping_indexnow(
        self, instance: FoyertechBlogPost, prev_state: dict | None = None
    ) -> dict:
        is_live = instance.status == "published" and (
            instance.published_at is None or instance.published_at <= timezone.now()
        )
        if is_live:
            return _safe_ping_indexnow(build_blog_post_url(instance.slug))
        return {"pinged": False, "url": None, "error": None}


class BlogPostListCreateView(_BlogPostHooksMixin, _BlogRevalidatingListCreateView):
    """Paginated list/create view for FoyertechBlogPost with filtering."""

    pagination_class = FlexiblePageNumberPagination

    def get_queryset(self):
        queryset = self.get_base_queryset()
        post_status = (self.request.query_params.get("status") or "").strip()
        if post_status:
            queryset = queryset.filter(status=post_status)

        category = (self.request.query_params.get("category") or "").strip()
        if category:
            if category.isdigit():
                queryset = queryset.filter(category_id=int(category))
            else:
                queryset = queryset.filter(category__slug=category)

        author = (self.request.query_params.get("author") or "").strip()
        if author:
            if author.isdigit():
                queryset = queryset.filter(author_id=int(author))
            else:
                queryset = queryset.filter(author__slug=author)

        featured = _parse_bool_param(self.request.query_params.get("featured"))
        if featured is not None:
            queryset = queryset.filter(featured=featured)

        search = (self.request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(subtitle__icontains=search)
                | Q(slug__icontains=search)
                | Q(excerpt__icontains=search)
            )
        return queryset


class BlogPostDetailView(_BlogPostHooksMixin, _BlogRevalidatingDetailView):
    """Retrieve, update, or delete a FoyertechBlogPost."""
