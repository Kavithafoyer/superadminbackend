"""Admin API views for foyertech_cms media, SMTP email configs, schemas, and content."""

from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from CRM.pagination import FlexiblePageNumberPagination
from foyertech_cms.models import (
    FoyertechEmailConfig,
    FoyertechEmailSettings,
    FoyertechIndustry,
    FoyertechMedia,
    FoyertechPage,
    FoyertechService,
)
from foyertech_cms.permissions import (
    FoyertechCmsAdminPermission,
    FoyertechCmsPublicApiKeyPermission,
)
from foyertech_cms.schemas import (
    INDUSTRY_SCHEMA,
    SERVICE_SCHEMA,
    get_all_schemas,
    get_page_schema,
)
from foyertech_cms.serializers import (
    FoyertechEmailConfigSerializer,
    FoyertechEmailSettingsSerializer,
    FoyertechIndustryDetailSerializer,
    FoyertechIndustryListSerializer,
    FoyertechMediaSerializer,
    FoyertechMediaUpdateSerializer,
    FoyertechMediaUploadSerializer,
    FoyertechPageDetailSerializer,
    FoyertechPageListSerializer,
    FoyertechServiceDetailSerializer,
    FoyertechServiceListSerializer,
    PublicContactNotifySerializer,
    TestEmailSerializer,
)
from foyertech_cms.services.email_service import (
    send_contact_admin_notification,
    send_contact_visitor_confirmation,
)
from foyertech_cms.services.email_tester import verify_and_send_test_email
from foyertech_cms.services.media_resolver import (
    expand_content_media,
    find_referencing_documents,
    scrub_media_references,
)
from foyertech_cms.services.r2_storage import delete_media_file, upload_media_file
from foyertech_cms.services.revalidation import trigger_revalidation


def _collect_tags(refs: list[dict]) -> list[str]:
    return [tag for ref in refs for tag in ref.get("tags", [])]


class MediaListCreateView(generics.ListCreateAPIView):
    """List paginated CMS media with filtering or upload a new media asset."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [FoyertechCmsAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    serializer_class = FoyertechMediaSerializer

    def get_queryset(self):
        queryset = FoyertechMedia.objects.all().order_by("-created_at", "-id")
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(alt__icontains=search) | Q(filename__icontains=search)
            )
        mime_type = (self.request.query_params.get("mime_type") or "").strip()
        if mime_type:
            queryset = queryset.filter(mime_type__startswith=mime_type)
        return queryset

    def create(self, request, *args, **kwargs):
        serializer = FoyertechMediaUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        uploaded_file = serializer.validated_data["file"]
        alt = serializer.validated_data["alt"]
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
            media = FoyertechMedia.objects.create(
                alt=alt,
                filename=upload_meta["filename"],
                r2_key=upload_meta["r2_key"],
                url=upload_meta["url"],
                mime_type=upload_meta["mime_type"],
                filesize=upload_meta["filesize"],
                width=upload_meta["width"],
                height=upload_meta["height"],
                created_by=request.user,
                updated_by=request.user,
            )
        except Exception:
            delete_media_file(upload_meta["r2_key"])
            raise

        return Response(
            FoyertechMediaSerializer(media).data,
            status=status.HTTP_201_CREATED,
        )


class MediaDetailView(APIView):
    """Retrieve media details with references, update alt text, or delete with guard."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [FoyertechCmsAdminPermission]

    def get(self, request, pk, *args, **kwargs):
        media = get_object_or_404(FoyertechMedia, pk=pk)
        data = FoyertechMediaSerializer(media).data
        data["referenced_by"] = find_referencing_documents(media.pk)
        return Response(data, status=status.HTTP_200_OK)

    def patch(self, request, pk, *args, **kwargs):
        media = get_object_or_404(FoyertechMedia, pk=pk)
        serializer = FoyertechMediaUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        old_alt = media.alt
        new_alt = serializer.validated_data.get("alt", old_alt)
        alt_changed = "alt" in serializer.validated_data and new_alt != old_alt

        if alt_changed:
            media.alt = new_alt
            media.updated_by = request.user
            media.save(update_fields=["alt", "updated_by", "updated_at"])
            refs = find_referencing_documents(media.pk)
            revalidation = trigger_revalidation(_collect_tags(refs))
        else:
            revalidation = {"triggered": False, "tags": [], "error": None}

        data = FoyertechMediaSerializer(media).data
        data["revalidation"] = revalidation
        return Response(data, status=status.HTTP_200_OK)

    def delete(self, request, pk, *args, **kwargs):
        media = get_object_or_404(FoyertechMedia, pk=pk)
        referenced_by = find_referencing_documents(media.pk)
        force = (request.query_params.get("force") or "").strip().lower() == "true"

        if referenced_by and not force:
            return Response(
                {
                    "detail": "Media is referenced by CMS documents.",
                    "referenced_by": referenced_by,
                },
                status=status.HTTP_409_CONFLICT,
            )

        r2_key = media.r2_key
        with transaction.atomic():
            scrub_tags = scrub_media_references(media)
            media.delete()
        delete_media_file(r2_key)

        tags = list(dict.fromkeys([*_collect_tags(referenced_by), *scrub_tags]))
        if tags:
            trigger_revalidation(tags)
        return Response(status=status.HTTP_204_NO_CONTENT)


class EmailConfigListCreateView(generics.ListCreateAPIView):
    """List all SMTP email configs or create a new encrypted config."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [FoyertechCmsAdminPermission]
    pagination_class = None
    serializer_class = FoyertechEmailConfigSerializer
    queryset = FoyertechEmailConfig.objects.all().order_by("-is_default", "name")

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, updated_by=self.request.user)


class EmailConfigDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update (preserving password when omitted/blank), or delete an email config."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [FoyertechCmsAdminPermission]
    serializer_class = FoyertechEmailConfigSerializer
    queryset = FoyertechEmailConfig.objects.all()

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)


class EmailConfigTestView(APIView):
    """Send a test email through a stored FoyertechEmailConfig without touching Django EMAIL_*."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [FoyertechCmsAdminPermission]

    def post(self, request, pk, *args, **kwargs):
        config = get_object_or_404(FoyertechEmailConfig, pk=pk)
        serializer = TestEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = verify_and_send_test_email(config, serializer.validated_data["to"])
        if result.get("ok"):
            return Response({"ok": True, "error": None}, status=status.HTTP_200_OK)
        return Response(
            {"ok": False, "error": result.get("error")},
            status=status.HTTP_400_BAD_REQUEST,
        )


class EmailSettingsDetailView(generics.RetrieveUpdateAPIView):
    """Retrieve or update the FoyertechEmailSettings singleton (pk=1)."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [FoyertechCmsAdminPermission]
    serializer_class = FoyertechEmailSettingsSerializer

    def get_object(self):
        return FoyertechEmailSettings.get_solo()

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)


class SchemaListView(APIView):
    """Return all 11 declarative CMS schemas (9 pages, service, industry)."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [FoyertechCmsAdminPermission]

    def get(self, request, *args, **kwargs):
        return Response(get_all_schemas(), status=status.HTTP_200_OK)


class _BaseContentDetailView(generics.RetrieveUpdateAPIView):
    """Shared retrieve/PUT/PATCH view for update-only CMS documents."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [FoyertechCmsAdminPermission]
    lookup_field = "slug"

    def get_revalidation_tags(self, instance) -> list[str]:
        raise NotImplementedError

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        updated_instance = serializer.save(updated_by=request.user)

        revalidation = trigger_revalidation(self.get_revalidation_tags(updated_instance))
        data = self.get_serializer(updated_instance).data
        data["revalidation"] = revalidation
        return Response(data, status=status.HTTP_200_OK)


class PageListView(generics.ListAPIView):
    """List the 9 global FoyertechPage documents (update-only, no POST)."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [FoyertechCmsAdminPermission]
    pagination_class = None
    serializer_class = FoyertechPageListSerializer
    queryset = FoyertechPage.objects.all().order_by("id")


class PageDetailView(_BaseContentDetailView):
    """Retrieve or update a FoyertechPage global document by slug (no DELETE)."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [FoyertechCmsAdminPermission]
    serializer_class = FoyertechPageDetailSerializer
    queryset = FoyertechPage.objects.all()

    def get_revalidation_tags(self, instance) -> list[str]:
        tags = [f"global:{instance.slug}"]
        if instance.slug == "about-page":
            tags.append("global:careers-page")
        return tags


class ServiceListView(generics.ListAPIView):
    """List the 6 FoyertechService documents ordered by display_order (no POST)."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [FoyertechCmsAdminPermission]
    pagination_class = None
    serializer_class = FoyertechServiceListSerializer
    queryset = FoyertechService.objects.all().order_by("display_order", "id")


class ServiceDetailView(_BaseContentDetailView):
    """Retrieve or update a FoyertechService document by slug (no DELETE)."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [FoyertechCmsAdminPermission]
    serializer_class = FoyertechServiceDetailSerializer
    queryset = FoyertechService.objects.all()

    def get_revalidation_tags(self, instance) -> list[str]:
        return ["collection:services", f"collection:services:{instance.slug}"]


class IndustryListView(generics.ListAPIView):
    """List the 6 FoyertechIndustry documents ordered by display_order (no POST)."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [FoyertechCmsAdminPermission]
    pagination_class = None
    serializer_class = FoyertechIndustryListSerializer
    queryset = FoyertechIndustry.objects.all().order_by("display_order", "id")


class IndustryDetailView(_BaseContentDetailView):
    """Retrieve or update a FoyertechIndustry document by slug (no DELETE)."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [FoyertechCmsAdminPermission]
    serializer_class = FoyertechIndustryDetailSerializer
    queryset = FoyertechIndustry.objects.all()

    def get_revalidation_tags(self, instance) -> list[str]:
        return ["collection:industries", f"collection:industries:{instance.slug}"]


def _serialize_public_collection_item(obj, schema: dict) -> dict:
    expanded = expand_content_media(schema, obj.content or {})
    return {
        **expanded,
        "id": obj.id,
        "title": obj.title,
        "slug": obj.slug,
        "displayOrder": obj.display_order,
        "updatedAt": obj.updated_at.isoformat(),
    }


class PublicPageDetailView(APIView):
    """Public read-only endpoint returning a global page with inline expanded media."""

    authentication_classes = []
    permission_classes = [FoyertechCmsPublicApiKeyPermission]
    http_method_names = ["get", "head", "options"]

    def get(self, request, slug, *args, **kwargs):
        page = get_object_or_404(FoyertechPage, slug=slug)
        try:
            schema = get_page_schema(page.slug)
        except KeyError as exc:
            raise Http404("Page schema not found.") from exc
        data = expand_content_media(schema, page.content or {})
        data["updatedAt"] = page.updated_at.isoformat()
        return Response(data, status=status.HTTP_200_OK)


class _BasePublicCollectionListView(APIView):
    """Shared unpaginated public list view for ordered CMS collections."""

    http_method_names = ["get", "head", "options"]
    model = None
    schema = None

    def get(self, request, *args, **kwargs):
        queryset = self.model.objects.all().order_by("display_order", "id")
        payload = [
            _serialize_public_collection_item(obj, self.schema) for obj in queryset
        ]
        return Response(payload, status=status.HTTP_200_OK)


class _BasePublicCollectionDetailView(APIView):
    """Shared public detail view by slug for ordered CMS collections."""

    http_method_names = ["get", "head", "options"]
    model = None
    schema = None

    def get(self, request, slug, *args, **kwargs):
        obj = get_object_or_404(self.model, slug=slug)
        return Response(
            _serialize_public_collection_item(obj, self.schema),
            status=status.HTTP_200_OK,
        )


class PublicServiceListView(_BasePublicCollectionListView):
    """Public read-only list of FoyertechService documents ordered by display_order."""

    authentication_classes = []
    permission_classes = [FoyertechCmsPublicApiKeyPermission]
    model = FoyertechService
    schema = SERVICE_SCHEMA


class PublicServiceDetailView(_BasePublicCollectionDetailView):
    """Public read-only detail of a FoyertechService document by slug."""

    authentication_classes = []
    permission_classes = [FoyertechCmsPublicApiKeyPermission]
    model = FoyertechService
    schema = SERVICE_SCHEMA


class PublicIndustryListView(_BasePublicCollectionListView):
    """Public read-only list of FoyertechIndustry documents ordered by display_order."""

    authentication_classes = []
    permission_classes = [FoyertechCmsPublicApiKeyPermission]
    model = FoyertechIndustry
    schema = INDUSTRY_SCHEMA


class PublicIndustryDetailView(_BasePublicCollectionDetailView):
    """Public read-only detail of a FoyertechIndustry document by slug."""

    authentication_classes = []
    permission_classes = [FoyertechCmsPublicApiKeyPermission]
    model = FoyertechIndustry
    schema = INDUSTRY_SCHEMA


def _safe_send_email(sender_fn, payload: dict) -> dict:
    try:
        return sender_fn(payload)
    except Exception as exc:
        return {"success": False, "skipped": False, "reason": None, "error": str(exc)}


class PublicContactNotifyView(APIView):
    """Public endpoint dispatching contact admin & visitor notification emails."""

    authentication_classes = []
    permission_classes = [FoyertechCmsPublicApiKeyPermission]
    http_method_names = ["post", "options"]

    def post(self, request, *args, **kwargs):
        serializer = PublicContactNotifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = dict(serializer.validated_data)

        admin_result = _safe_send_email(send_contact_admin_notification, payload)
        visitor_result = _safe_send_email(send_contact_visitor_confirmation, payload)
        return Response(
            {
                "success": True,
                "adminNotification": admin_result,
                "visitorConfirmation": visitor_result,
            },
            status=status.HTTP_200_OK,
        )
