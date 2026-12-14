"""Admin API views for pegatto_cms content, media, demos, assessments, and email config."""

import logging

from django.db import transaction
from django.db.models import Count, Max, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from CRM.pagination import FlexiblePageNumberPagination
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
from pegatto_cms.permissions import PegattoCmsAdminPermission
from pegatto_cms.schemas import get_all_schemas
from pegatto_cms.serializers import (
    PegattoAdminCommentOverviewSerializer,
    PegattoAdminCommentReplySerializer,
    PegattoAdminCommentSerializer,
    PegattoAssessmentSubmissionSerializer,
    PegattoAssessmentTemplateSerializer,
    PegattoAuthorSerializer,
    PegattoCategorySerializer,
    PegattoCommentStatusSerializer,
    PegattoEmailConfigSerializer,
    PegattoEmailSettingsSerializer,
    PegattoLandingPageSerializer,
    PegattoMediaSerializer,
    PegattoMediaUpdateSerializer,
    PegattoMediaUploadSerializer,
    PegattoNewsletterSubscriberSerializer,
    PegattoPageDetailSerializer,
    PegattoPageListSerializer,
    PegattoPostSerializer,
    PegattoProductDemoSerializer,
    PegattoProductPageDetailSerializer,
    PegattoProductPageListSerializer,
    PegattoTagSerializer,
    TestEmailSerializer,
)
from pegatto_cms.services.email_service import verify_and_send_test_email
from pegatto_cms.services.indexnow import (
    build_landing_page_url,
    build_post_url,
    ping_indexnow,
)
from pegatto_cms.services.media_refs import (
    find_referencing_documents,
    scrub_media_references,
)
from pegatto_cms.services.r2_storage import delete_media_file, upload_media_file
from pegatto_cms.services.revalidation import trigger_revalidation

logger = logging.getLogger(__name__)


def _collect_tags(refs: list[dict]) -> list[str]:
    return [tag for ref in refs for tag in ref.get("tags", [])]


def _safe_trigger_revalidation(tags: list[str]) -> dict:
    """Call trigger_revalidation safely so webhook failures never abort a save."""
    deduped = list(dict.fromkeys(tag for tag in (tags or []) if tag))
    if not deduped:
        return {"triggered": False, "tags": [], "error": None}
    try:
        return trigger_revalidation(deduped)
    except Exception as exc:
        logger.warning("Pegatto revalidation failed unexpectedly: %s", exc)
        return {"triggered": False, "tags": deduped, "error": str(exc)}


def _safe_ping_indexnow(url: str) -> dict:
    """Call ping_indexnow safely so IndexNow failures never abort a publish."""
    if not url:
        return {"pinged": False, "url": None, "error": None}
    try:
        return ping_indexnow(url)
    except Exception as exc:
        logger.warning("Pegatto IndexNow ping failed unexpectedly: %s", exc)
        return {"pinged": False, "url": url, "error": str(exc)}


def _parse_bool_param(raw: str | None) -> bool | None:
    val = (raw or "").strip().lower()
    if val in {"true", "1", "yes"}:
        return True
    if val in {"false", "0", "no"}:
        return False
    return None


class _PegattoAdminAuthMixin:
    """Shared JWT + SuperAdmin non-partner permission mixin."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [PegattoCmsAdminPermission]


class _RevalidationHooksMixin:
    """Shared revalidation, audit user, and optional IndexNow hooks for CRUD views."""

    track_audit_users = False

    def capture_prev_state(self, instance) -> dict:
        return {}

    def get_revalidation_tags(self, instance, prev_state: dict | None = None) -> list[str]:
        return []

    def maybe_ping_indexnow(self, instance, prev_state: dict | None = None) -> dict | None:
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


class _RevalidatingListCreateView(
    _PegattoAdminAuthMixin, _RevalidationHooksMixin, generics.ListCreateAPIView
):
    """List/create view firing revalidation (and optional IndexNow) on create."""

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        save_kwargs = (
            {"created_by": request.user, "updated_by": request.user}
            if self.track_audit_users
            else {}
        )
        instance = serializer.save(**save_kwargs)
        return self._build_write_response(instance, status.HTTP_201_CREATED)


class _RevalidatingDetailView(
    _PegattoAdminAuthMixin, _RevalidationHooksMixin, generics.RetrieveUpdateDestroyAPIView
):
    """Retrieve/update/delete view firing revalidation (and optional IndexNow)."""

    def get_queryset(self):
        return self.get_base_queryset()

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        prev_state = self.capture_prev_state(instance)
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        save_kwargs = {"updated_by": request.user} if self.track_audit_users else {}
        updated = serializer.save(**save_kwargs)
        return self._build_write_response(
            updated, status.HTTP_200_OK, prev_state=prev_state
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        tags = self.get_revalidation_tags(instance)
        instance.delete()
        _safe_trigger_revalidation(tags)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MediaListCreateView(_PegattoAdminAuthMixin, generics.ListCreateAPIView):
    """List paginated PegattoMedia with filters or upload an image/video to R2."""

    pagination_class = FlexiblePageNumberPagination
    serializer_class = PegattoMediaSerializer

    def get_queryset(self):
        queryset = PegattoMedia.objects.select_related("category").order_by(
            "-created_at", "-id"
        )
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(alt__icontains=search) | Q(filename__icontains=search)
            )
        resource_type = (self.request.query_params.get("resource_type") or "").strip()
        if resource_type:
            queryset = queryset.filter(resource_type=resource_type)
        category = (self.request.query_params.get("category") or "").strip()
        if category:
            if category.isdigit():
                queryset = queryset.filter(category_id=int(category))
            else:
                queryset = queryset.filter(category__slug=category)
        return queryset

    def create(self, request, *args, **kwargs):
        serializer = PegattoMediaUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        uploaded_file = serializer.validated_data["file"]
        content_type = (
            getattr(uploaded_file, "content_type", "") or "application/octet-stream"
        )

        try:
            upload_meta = upload_media_file(
                uploaded_file,
                uploaded_file.name,
                content_type,
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        try:
            media = PegattoMedia.objects.create(
                alt=serializer.validated_data["alt"],
                caption=serializer.validated_data.get("caption", ""),
                notes=serializer.validated_data.get("notes", ""),
                category=serializer.validated_data.get("category"),
                filename=upload_meta["filename"],
                r2_key=upload_meta["r2_key"],
                url=upload_meta["url"],
                mime_type=upload_meta["mime_type"],
                resource_type=upload_meta["resource_type"],
                filesize=upload_meta["filesize"],
                width=upload_meta["width"],
                height=upload_meta["height"],
                created_by=request.user,
                updated_by=request.user,
            )
        except Exception:
            try:
                delete_media_file(upload_meta["r2_key"])
            except Exception as cleanup_exc:
                logger.warning(
                    "Failed to roll back uploaded media %s after DB error: %s",
                    upload_meta.get("r2_key"),
                    cleanup_exc,
                )
            raise

        return Response(
            PegattoMediaSerializer(media).data,
            status=status.HTTP_201_CREATED,
        )


class MediaDetailView(_PegattoAdminAuthMixin, APIView):
    """Retrieve media with references, update metadata, or delete with 409 guard."""

    def get(self, request, pk, *args, **kwargs):
        media = get_object_or_404(PegattoMedia, pk=pk)
        data = PegattoMediaSerializer(media).data
        data["referenced_by"] = find_referencing_documents(media)
        return Response(data, status=status.HTTP_200_OK)

    def patch(self, request, pk, *args, **kwargs):
        media = get_object_or_404(PegattoMedia, pk=pk)
        serializer = PegattoMediaUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        old_alt = media.alt
        validated = serializer.validated_data
        alt_changed = "alt" in validated and validated["alt"] != old_alt

        if validated:
            for field in ("alt", "caption", "notes", "category"):
                if field in validated:
                    setattr(media, field, validated[field])
            media.updated_by = request.user
            media.save()

        if alt_changed:
            refs = find_referencing_documents(media)
            revalidation = _safe_trigger_revalidation(_collect_tags(refs))
        else:
            revalidation = {"triggered": False, "tags": [], "error": None}

        data = PegattoMediaSerializer(media).data
        data["revalidation"] = revalidation
        return Response(data, status=status.HTTP_200_OK)

    def delete(self, request, pk, *args, **kwargs):
        media = get_object_or_404(PegattoMedia, pk=pk)
        referenced_by = find_referencing_documents(media)
        force = (request.query_params.get("force") or "").strip().lower() == "true"

        if referenced_by and not force:
            return Response(
                {
                    "detail": "Media is referenced by CMS documents.",
                    "referenced_by": referenced_by,
                },
                status=status.HTTP_409_CONFLICT,
            )

        delete_media_file(media.r2_key)
        with transaction.atomic():
            scrub_tags = scrub_media_references(media.pk)
            # Clear thumbnail_url before deleting media because ON DELETE SET NULL bypasses model.save().
            PegattoProductDemo.objects.filter(custom_thumbnail=media).update(
                custom_thumbnail=None,
                thumbnail_url="",
            )
            media.delete()

        tags = list(dict.fromkeys([*_collect_tags(referenced_by), *scrub_tags]))
        if tags:
            _safe_trigger_revalidation(tags)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AuthorListCreateView(_PegattoAdminAuthMixin, generics.ListCreateAPIView):
    """Unpaginated list/create view for PegattoAuthor."""

    pagination_class = None
    serializer_class = PegattoAuthorSerializer
    queryset = PegattoAuthor.objects.select_related("avatar").order_by("name", "id")


class AuthorDetailView(_PegattoAdminAuthMixin, generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete a PegattoAuthor."""

    serializer_class = PegattoAuthorSerializer
    queryset = PegattoAuthor.objects.select_related("avatar").all()


class _CategoryHooksMixin:
    serializer_class = PegattoCategorySerializer
    queryset = PegattoCategory.objects.all().order_by("name", "id")

    def get_revalidation_tags(self, instance, prev_state: dict | None = None) -> list[str]:
        return ["pegatto:categories"]


class CategoryListCreateView(_CategoryHooksMixin, _RevalidatingListCreateView):
    """Unpaginated list/create view for PegattoCategory."""

    pagination_class = None


class CategoryDetailView(_CategoryHooksMixin, _RevalidatingDetailView):
    """Retrieve, update, or delete a PegattoCategory."""


class _TagHooksMixin:
    serializer_class = PegattoTagSerializer

    def get_base_queryset(self):
        return PegattoTag.objects.all().order_by("name", "id")

    def get_revalidation_tags(self, instance, prev_state: dict | None = None) -> list[str]:
        return ["pegatto:tags"]


class TagListCreateView(_TagHooksMixin, _RevalidatingListCreateView):
    """Unpaginated list/create view for PegattoTag with ?search= support."""

    pagination_class = None

    def get_queryset(self):
        queryset = self.get_base_queryset()
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(slug__icontains=search)
            )
        return queryset


class TagDetailView(_TagHooksMixin, _RevalidatingDetailView):
    """Retrieve, update, or delete a PegattoTag."""


class _PostHooksMixin:
    serializer_class = PegattoPostSerializer
    track_audit_users = True

    def get_base_queryset(self):
        return (
            PegattoPost.objects.select_related(
                "featured_image", "meta_image", "category", "author"
            )
            .prefetch_related("tags")
            .order_by("-updated_at", "-id")
        )

    def capture_prev_state(self, instance: PegattoPost) -> dict:
        return {"slug": instance.slug, "status": instance.status}

    def get_revalidation_tags(
        self, instance: PegattoPost, prev_state: dict | None = None
    ) -> list[str]:
        tags = ["pegatto:posts", f"pegatto:post:{instance.slug}"]
        old_slug = (prev_state or {}).get("slug")
        if old_slug and old_slug != instance.slug:
            tags.append(f"pegatto:post:{old_slug}")
        return tags

    def maybe_ping_indexnow(
        self, instance: PegattoPost, prev_state: dict | None = None
    ) -> dict:
        old_status = (prev_state or {}).get("status")
        if instance.status == "published" and old_status != "published":
            return _safe_ping_indexnow(build_post_url(instance.slug))
        return {"pinged": False, "url": None, "error": None}


class PostListCreateView(_PostHooksMixin, _RevalidatingListCreateView):
    """Paginated list/create view for PegattoPost."""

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
        featured = _parse_bool_param(self.request.query_params.get("featured"))
        if featured is not None:
            queryset = queryset.filter(featured=featured)
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(slug__icontains=search)
                | Q(excerpt__icontains=search)
            )
        return queryset


class PostDetailView(_PostHooksMixin, _RevalidatingDetailView):
    """Retrieve, update, or delete a PegattoPost."""


class _LandingPageHooksMixin:
    serializer_class = PegattoLandingPageSerializer
    track_audit_users = True

    def get_base_queryset(self):
        return (
            PegattoLandingPage.objects.select_related(
                "hero_image", "inside_image", "roles_image", "meta_image"
            )
            .prefetch_related("tags")
            .order_by("-updated_at", "-id")
        )

    def capture_prev_state(self, instance: PegattoLandingPage) -> dict:
        return {
            "industry": instance.industry,
            "slug": instance.slug,
            "status": instance.status,
        }

    def get_revalidation_tags(
        self, instance: PegattoLandingPage, prev_state: dict | None = None
    ) -> list[str]:
        tags = [
            f"pegatto:landing-pages:{instance.industry}",
            f"pegatto:landing-page:{instance.industry}:{instance.slug}",
        ]
        if prev_state:
            old_industry = prev_state.get("industry")
            old_slug = prev_state.get("slug")
            if old_industry and old_industry != instance.industry:
                tags.append(f"pegatto:landing-pages:{old_industry}")
            if old_industry and old_slug and (old_industry, old_slug) != (
                instance.industry,
                instance.slug,
            ):
                tags.append(f"pegatto:landing-page:{old_industry}:{old_slug}")
        return tags

    def maybe_ping_indexnow(
        self, instance: PegattoLandingPage, prev_state: dict | None = None
    ) -> dict:
        old_status = (prev_state or {}).get("status")
        if instance.status == "published" and old_status != "published":
            return _safe_ping_indexnow(
                build_landing_page_url(instance.industry, instance.slug)
            )
        return {"pinged": False, "url": None, "error": None}


class LandingPageListCreateView(_LandingPageHooksMixin, _RevalidatingListCreateView):
    """Paginated list/create view for 7-tab PegattoLandingPage."""

    pagination_class = FlexiblePageNumberPagination

    def get_queryset(self):
        queryset = self.get_base_queryset()
        industry = (self.request.query_params.get("industry") or "").strip()
        if industry:
            queryset = queryset.filter(industry=industry)
        lp_status = (self.request.query_params.get("status") or "").strip()
        if lp_status:
            queryset = queryset.filter(status=lp_status)
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(slug__icontains=search)
                | Q(hero_h1__icontains=search)
            )
        return queryset


class LandingPageDetailView(_LandingPageHooksMixin, _RevalidatingDetailView):
    """Retrieve, update, or delete a PegattoLandingPage."""


class _ProductDemoHooksMixin:
    serializer_class = PegattoProductDemoSerializer
    track_audit_users = True
    queryset = PegattoProductDemo.objects.select_related(
        "video", "custom_thumbnail"
    ).order_by("-created_at", "-id")

    def get_revalidation_tags(self, instance, prev_state: dict | None = None) -> list[str]:
        return ["pegatto:product-demos"]


class ProductDemoListCreateView(_ProductDemoHooksMixin, _RevalidatingListCreateView):
    """Unpaginated list/create view for PegattoProductDemo."""

    pagination_class = None


class ProductDemoDetailView(_ProductDemoHooksMixin, _RevalidatingDetailView):
    """Retrieve, update, or delete a PegattoProductDemo."""


class _AssessmentTemplateHooksMixin:
    serializer_class = PegattoAssessmentTemplateSerializer
    track_audit_users = True
    queryset = PegattoAssessmentTemplate.objects.all().order_by("product", "id")

    def capture_prev_state(self, instance: PegattoAssessmentTemplate) -> dict:
        return {"product": instance.product}

    def get_revalidation_tags(
        self, instance: PegattoAssessmentTemplate, prev_state: dict | None = None
    ) -> list[str]:
        tags = [f"pegatto:assessment:{instance.product}"]
        old_product = (prev_state or {}).get("product")
        if old_product and old_product != instance.product:
            tags.append(f"pegatto:assessment:{old_product}")
        return tags


class AssessmentTemplateListCreateView(
    _AssessmentTemplateHooksMixin, _RevalidatingListCreateView
):
    """Unpaginated list/create view for PegattoAssessmentTemplate."""

    pagination_class = None


class AssessmentTemplateDetailView(
    _AssessmentTemplateHooksMixin, _RevalidatingDetailView
):
    """Retrieve, update, or delete a PegattoAssessmentTemplate."""


class EmailConfigListCreateView(_PegattoAdminAuthMixin, generics.ListCreateAPIView):
    """Unpaginated list/create view for encrypted PegattoEmailConfig profiles."""

    pagination_class = None
    serializer_class = PegattoEmailConfigSerializer
    queryset = PegattoEmailConfig.objects.all().order_by("-is_default", "name", "id")

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, updated_by=self.request.user)


class EmailConfigDetailView(
    _PegattoAdminAuthMixin, generics.RetrieveUpdateDestroyAPIView
):
    """Retrieve, update (preserving omitted/blank password), or delete email config."""

    serializer_class = PegattoEmailConfigSerializer
    queryset = PegattoEmailConfig.objects.all()

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)


class EmailConfigTestView(_PegattoAdminAuthMixin, APIView):
    """Verify SMTP credentials and send a test email through PegattoEmailConfig."""

    def post(self, request, pk, *args, **kwargs):
        config = get_object_or_404(PegattoEmailConfig, pk=pk)
        serializer = TestEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = verify_and_send_test_email(config, serializer.validated_data["to"])
        if result.get("ok"):
            return Response({"ok": True, "error": None}, status=status.HTTP_200_OK)
        return Response(
            {"ok": False, "error": result.get("error")},
            status=status.HTTP_400_BAD_REQUEST,
        )


class EmailSettingsDetailView(_PegattoAdminAuthMixin, generics.RetrieveUpdateAPIView):
    """Retrieve or update the PegattoEmailSettings singleton (pk=1)."""

    serializer_class = PegattoEmailSettingsSerializer

    def get_object(self):
        return PegattoEmailSettings.get_solo()

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)


def _resolve_admin_commenter_identity(user) -> tuple[str, str]:
    """Derive display name and email for admin-authored comment replies."""
    full_name = ""
    if hasattr(user, "get_full_name") and callable(user.get_full_name):
        full_name = (user.get_full_name() or "").strip()
    name = (
        full_name
        or (getattr(user, "first_name", "") or "").strip()
        or (getattr(user, "username", "") or "").strip()
        or "Pegatto Team"
    )
    email = (getattr(user, "email", "") or "").strip() or "admin@pegatto.in"
    return name[:100], email[:254]


def _build_comment_tree(comments) -> list[dict]:
    """Assemble ordered comments into a nested tree, promoting orphaned replies."""
    serialized = PegattoAdminCommentSerializer(comments, many=True).data
    items_by_id = {item["id"]: dict(item) for item in serialized}
    top_level: list[dict] = []
    for item in items_by_id.values():
        parent_id = item.get("parent")
        if parent_id is not None and parent_id != item["id"] and parent_id in items_by_id:
            items_by_id[parent_id]["replies"].append(item)
        else:
            top_level.append(item)
    return top_level


class CommentsOverviewView(_PegattoAdminAuthMixin, generics.ListAPIView):
    """Unpaginated post summary list sorted by pending_comments DESC, total_comments DESC, -id."""

    pagination_class = None
    serializer_class = PegattoAdminCommentOverviewSerializer

    def get_queryset(self):
        return PegattoPost.objects.annotate(
            total_comments=Count("comments"),
            pending_comments=Count("comments", filter=Q(comments__status="pending")),
            published_comments=Count("comments", filter=Q(comments__status="published")),
            spam_comments=Count("comments", filter=Q(comments__status="spam")),
            latest_comment_at=Max("comments__created_at"),
        ).order_by("-pending_comments", "-total_comments", "-id")


class CommentThreadView(_PegattoAdminAuthMixin, generics.ListAPIView):
    """Unpaginated nested comment thread for a post with real commenter_email and all statuses."""

    pagination_class = None
    serializer_class = PegattoAdminCommentSerializer

    def get(self, request, post_id, *args, **kwargs):
        post = get_object_or_404(PegattoPost, pk=post_id)
        comments = PegattoComment.objects.filter(post=post).order_by("created_at", "id")
        return Response(_build_comment_tree(comments), status=status.HTTP_200_OK)


class CommentReplyView(_PegattoAdminAuthMixin, APIView):
    """Create a published admin-authored reply (is_author=True) and trigger revalidation."""

    def post(self, request, *args, **kwargs):
        serializer = PegattoAdminCommentReplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        post_id = serializer.validated_data["post_id"]
        parent_id = serializer.validated_data.get("parent_id")
        content = serializer.validated_data["content"]

        post = get_object_or_404(PegattoPost, pk=post_id)
        parent = None
        if parent_id is not None:
            parent = PegattoComment.objects.filter(pk=parent_id).first()
            if parent is None:
                return Response(
                    {"parent_id": ["Parent comment not found."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if parent.post_id != post.pk:
                return Response(
                    {"parent_id": ["Parent comment does not belong to the specified post."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        admin_name, admin_email = _resolve_admin_commenter_identity(request.user)
        comment = PegattoComment.objects.create(
            post=post,
            parent=parent,
            commenter_name=admin_name,
            commenter_email=admin_email,
            content=content,
            status="published",
            is_author=True,
        )

        tags = [f"pegatto:comments:{post.slug}"] if post.slug else []
        revalidation = _safe_trigger_revalidation(tags)
        data = PegattoAdminCommentSerializer(comment).data
        data["revalidation"] = revalidation
        return Response(data, status=status.HTTP_201_CREATED)


class CommentStatusUpdateView(_PegattoAdminAuthMixin, APIView):
    """Update a comment's moderation status and trigger post comment cache revalidation."""

    def patch(self, request, pk, *args, **kwargs):
        comment = get_object_or_404(PegattoComment.objects.select_related("post"), pk=pk)
        serializer = PegattoCommentStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        comment.status = serializer.validated_data["status"]
        comment.save(update_fields=["status", "updated_at"])

        post_slug = comment.post.slug if comment.post_id and comment.post else ""
        tags = [f"pegatto:comments:{post_slug}"] if post_slug else []
        revalidation = _safe_trigger_revalidation(tags)
        data = PegattoAdminCommentSerializer(comment).data
        data["revalidation"] = revalidation
        return Response(data, status=status.HTTP_200_OK)


class CommentDeleteView(_PegattoAdminAuthMixin, generics.DestroyAPIView):
    """Delete a comment (cascade-deleting child replies) and revalidate post comments."""

    queryset = PegattoComment.objects.select_related("post").all()

    def destroy(self, request, *args, **kwargs):
        comment = self.get_object()
        post_slug = comment.post.slug if comment.post_id and comment.post else ""
        comment.delete()
        if post_slug:
            _safe_trigger_revalidation([f"pegatto:comments:{post_slug}"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class NewsletterSubscriberListCreateView(_PegattoAdminAuthMixin, generics.ListCreateAPIView):
    """Paginated list/create view for PegattoNewsletterSubscriber with status/source/search filters."""

    pagination_class = FlexiblePageNumberPagination
    serializer_class = PegattoNewsletterSubscriberSerializer

    def get_queryset(self):
        queryset = PegattoNewsletterSubscriber.objects.all().order_by("-created_at", "-id")
        sub_status = (self.request.query_params.get("status") or "").strip()
        if sub_status:
            queryset = queryset.filter(status=sub_status)
        source = (self.request.query_params.get("source") or "").strip()
        if source:
            queryset = queryset.filter(source=source)
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(email__icontains=search) | Q(name__icontains=search)
            )
        return queryset


class NewsletterSubscriberDetailView(
    _PegattoAdminAuthMixin, generics.RetrieveUpdateDestroyAPIView
):
    """Retrieve, update, or delete a PegattoNewsletterSubscriber."""

    serializer_class = PegattoNewsletterSubscriberSerializer
    queryset = PegattoNewsletterSubscriber.objects.all()


class AssessmentSubmissionListView(_PegattoAdminAuthMixin, generics.ListAPIView):
    """Paginated read-only list view for PegattoAssessmentSubmission with diagnostic filters."""

    pagination_class = FlexiblePageNumberPagination
    serializer_class = PegattoAssessmentSubmissionSerializer

    def get_queryset(self):
        queryset = PegattoAssessmentSubmission.objects.all().order_by("-created_at", "-id")
        product = (self.request.query_params.get("product") or "").strip()
        if product:
            queryset = queryset.filter(product=product)
        band = (self.request.query_params.get("band") or "").strip()
        if band:
            queryset = queryset.filter(band__iexact=band)
        requested_demo = _parse_bool_param(self.request.query_params.get("requested_demo"))
        if requested_demo is not None:
            queryset = queryset.filter(requested_demo=requested_demo)
        crm_sync_status = (self.request.query_params.get("crm_sync_status") or "").strip()
        if crm_sync_status:
            queryset = queryset.filter(crm_sync_status=crm_sync_status)
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(submitter_name__icontains=search)
                | Q(submitter_email__icontains=search)
                | Q(submitter_company__icontains=search)
            )
        return queryset


class AssessmentSubmissionDetailView(
    _PegattoAdminAuthMixin, generics.RetrieveDestroyAPIView
):
    """Retrieve or delete a PegattoAssessmentSubmission."""

    serializer_class = PegattoAssessmentSubmissionSerializer
    queryset = PegattoAssessmentSubmission.objects.all()


class SchemaListView(_PegattoAdminAuthMixin, APIView):
    """Return all 7 declarative Pegatto CMS schemas (6 pages + product-page)."""

    def get(self, request, *args, **kwargs):
        return Response(get_all_schemas(), status=status.HTTP_200_OK)


class _BasePegattoContentDetailView(
    _PegattoAdminAuthMixin, generics.RetrieveUpdateAPIView
):
    """Shared retrieve/PUT/PATCH view for update-only schema-backed CMS documents."""

    lookup_field = "slug"

    def get_revalidation_tags(self, instance) -> list[str]:
        raise NotImplementedError

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        updated_instance = serializer.save(updated_by=request.user)

        revalidation = _safe_trigger_revalidation(
            self.get_revalidation_tags(updated_instance)
        )
        data = self.get_serializer(updated_instance).data
        data["revalidation"] = revalidation
        return Response(data, status=status.HTTP_200_OK)


class PageListView(_PegattoAdminAuthMixin, generics.ListAPIView):
    """List the 6 global PegattoPage documents unpaginated ordered by id."""

    pagination_class = None
    serializer_class = PegattoPageListSerializer
    queryset = PegattoPage.objects.all().order_by("id")


class PageDetailView(_BasePegattoContentDetailView):
    """Retrieve or update a PegattoPage global document by slug (no POST/DELETE)."""

    serializer_class = PegattoPageDetailSerializer
    queryset = PegattoPage.objects.all()

    def get_revalidation_tags(self, instance: PegattoPage) -> list[str]:
        return ["pegatto:pages", f"pegatto:page:{instance.slug}"]


class ProductPageListView(_PegattoAdminAuthMixin, generics.ListAPIView):
    """List the 5 PegattoProductPage documents unpaginated ordered by display_order, id."""

    pagination_class = None
    serializer_class = PegattoProductPageListSerializer
    queryset = PegattoProductPage.objects.all().order_by("display_order", "id")


class ProductPageDetailView(_BasePegattoContentDetailView):
    """Retrieve or update a PegattoProductPage document by slug (no POST/DELETE)."""

    serializer_class = PegattoProductPageDetailSerializer
    queryset = PegattoProductPage.objects.all()

    def get_revalidation_tags(self, instance: PegattoProductPage) -> list[str]:
        return ["pegatto:products", f"pegatto:product:{instance.slug}"]
