"""Public read and public write API views for pegatto_cms."""

import logging
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import F, Value
from django.db.models.functions import Greatest
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from pegatto_cms.models import (
    PegattoAssessmentSubmission,
    PegattoAssessmentTemplate,
    PegattoCategory,
    PegattoComment,
    PegattoLandingPage,
    PegattoMedia,
    PegattoNewsletterSubscriber,
    PegattoPage,
    PegattoPost,
    PegattoProductDemo,
    PegattoProductPage,
    PegattoTag,
)
from pegatto_cms.permissions import PegattoCmsPublicApiKeyPermission
from pegatto_cms.schemas import PRODUCT_PAGE_SCHEMA, get_page_schema
from pegatto_cms.public_serializers import (
    PublicAssessmentBookDemoSerializer,
    PublicAssessmentSubmitSerializer,
    PublicAssessmentTemplateSerializer,
    PublicBlogPostSerializer,
    PublicCategorySerializer,
    PublicCommentCreateSerializer,
    PublicCommentLikeSerializer,
    PublicContactSerializer,
    PublicLandingPageSerializer,
    PublicNewsletterSerializer,
    PublicPartnerRegisterSerializer,
    PublicProductDemoSerializer,
    PublicTagSerializer,
    build_public_comment_tree,
    resolve_assessment_band,
    score_related_posts,
    serialize_public_comment,
)
from pegatto_cms.services.crm_sync import (
    build_crm_lead_payload,
    normalize_product_key,
    send_lead_to_crm,
)
from pegatto_cms.services.email_service import (
    send_notification_email,
    send_partner_confirmation_email,
    send_visitor_confirmation_email,
)
from pegatto_cms.services.media_resolver import (
    collect_media_ids,
    resolve_content_media_map,
)
from pegatto_cms.services.revalidation import trigger_revalidation

logger = logging.getLogger(__name__)


def _published_posts_queryset():
    return (
        PegattoPost.objects.filter(status="published")
        .select_related(
            "featured_image",
            "meta_image",
            "category",
            "author",
            "author__avatar",
        )
        .prefetch_related("tags")
        .order_by("-published_at", "-id")
    )


def _published_landing_pages_queryset():
    return (
        PegattoLandingPage.objects.filter(status="published")
        .select_related("hero_image", "inside_image", "roles_image", "meta_image")
        .prefetch_related("tags")
        .order_by("-updated_at", "-id")
    )


def _extract_error_message(errors: Any) -> str:
    if isinstance(errors, list) and errors:
        return _extract_error_message(errors[0])
    if isinstance(errors, dict) and errors:
        for val in errors.values():
            msg = _extract_error_message(val)
            if msg:
                return msg
    if errors:
        return str(errors)
    return "Invalid request payload."


def _validation_error_response(serializer) -> Response:
    errors = serializer.errors
    return Response(
        {
            "success": False,
            "error": _extract_error_message(errors),
            "errors": errors,
        },
        status=status.HTTP_400_BAD_REQUEST,
    )


def _run_safely(label: str, fn, *args, **kwargs) -> None:
    try:
        fn(*args, **kwargs)
    except Exception as exc:
        logger.warning("%s failed: %s", label, exc)


def _safe_send_notification_email(event_type: str, data: dict[str, Any]) -> None:
    _run_safely(
        f"Public notification email ({event_type})",
        send_notification_email,
        event_type,
        data,
    )


def _safe_send_partner_confirmation_email(data: dict[str, Any]) -> None:
    _run_safely("Partner confirmation email", send_partner_confirmation_email, data)


def _safe_send_visitor_confirmation_email(
    event_type: str, data: dict[str, Any]
) -> None:
    _run_safely(
        f"Pegatto {event_type} visitor confirmation email",
        send_visitor_confirmation_email,
        event_type,
        data,
    )


def _safe_trigger_revalidation(tags: list[str]) -> None:
    _run_safely("Public revalidation", trigger_revalidation, tags)


def _upsert_newsletter_subscriber(email: str, name: str, source: str) -> None:
    """Create or reactivate a newsletter subscriber without failing lead submission."""
    safe_name = (name or "")[:200]
    try:
        existing = PegattoNewsletterSubscriber.objects.filter(
            email__iexact=email
        ).first()
        if existing is not None:
            if existing.status != "active":
                existing.status = "active"
                existing.unsubscribed_at = None
                if safe_name:
                    existing.name = safe_name
                existing.save()
        else:
            PegattoNewsletterSubscriber.objects.create(
                email=email,
                name=safe_name,
                status="active",
                source=source,
            )
    except Exception as exc:
        logger.warning("Newsletter cross-subscription error for %s: %s", email, exc)


class _PegattoPublicBaseMixin:
    """Shared API key auth and permission mixin for all public endpoints."""

    authentication_classes = []
    permission_classes = [PegattoCmsPublicApiKeyPermission]


class _PegattoPublicReadMixin(_PegattoPublicBaseMixin):
    """Enforce GET-only methods and disable pagination on all public read endpoints."""

    pagination_class = None
    http_method_names = ["get", "head", "options"]


class _PegattoPublicWriteMixin(_PegattoPublicBaseMixin):
    """Enforce POST-only methods on all public write endpoints."""

    http_method_names = ["post", "options"]


class PublicPostListView(_PegattoPublicReadMixin, generics.ListAPIView):
    """Return all published blog posts unpaginated in BlogPost camelCase shape."""

    serializer_class = PublicBlogPostSerializer

    def get_queryset(self):
        return _published_posts_queryset()


class PublicPostDetailView(_PegattoPublicReadMixin, APIView):
    """Return a single published blog post by slug or 404."""

    def get(self, request, slug, *args, **kwargs):
        post = get_object_or_404(_published_posts_queryset(), slug=slug)
        return Response(PublicBlogPostSerializer(post).data, status=status.HTTP_200_OK)


class PublicLandingPageListView(_PegattoPublicReadMixin, generics.ListAPIView):
    """Return published landing pages unpaginated with optional ?industry= filter."""

    serializer_class = PublicLandingPageSerializer

    def get_queryset(self):
        queryset = _published_landing_pages_queryset()
        industry = (self.request.query_params.get("industry") or "").strip()
        if industry:
            queryset = queryset.filter(industry=industry)
        return queryset


class PublicLandingPageDetailView(_PegattoPublicReadMixin, APIView):
    """Return a single published landing page with scored top-3 relatedPosts."""

    def get(self, request, industry, slug, *args, **kwargs):
        page = get_object_or_404(
            _published_landing_pages_queryset(), industry=industry, slug=slug
        )
        related_posts = score_related_posts(page, _published_posts_queryset(), limit=3)
        serializer = PublicLandingPageSerializer(
            page, context={"related_posts": related_posts}
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class PublicProductDemoListView(_PegattoPublicReadMixin, generics.ListAPIView):
    """Return product demos unpaginated ordered -created_at, -id with ?product= filter."""

    serializer_class = PublicProductDemoSerializer

    def get_queryset(self):
        queryset = PegattoProductDemo.objects.select_related(
            "video", "custom_thumbnail"
        ).order_by("-created_at", "-id")
        product = (self.request.query_params.get("product") or "").strip()
        if product:
            queryset = queryset.filter(product=product)
        return queryset


class PublicCategoryListView(_PegattoPublicReadMixin, generics.ListAPIView):
    """Return all blog categories unpaginated ordered by name ASC."""

    serializer_class = PublicCategorySerializer
    queryset = PegattoCategory.objects.all().order_by("name", "id")


class PublicTagListView(_PegattoPublicReadMixin, generics.ListAPIView):
    """Return all tags unpaginated ordered by name ASC."""

    serializer_class = PublicTagSerializer
    queryset = PegattoTag.objects.all().order_by("name", "id")


class PublicAssessmentTemplateDetailView(_PegattoPublicReadMixin, APIView):
    """Return assessment template for a product or 404."""

    def get(self, request, product, *args, **kwargs):
        product_key = (product or "").strip().lower()
        if product_key.startswith("pegatto-"):
            product_key = product_key[len("pegatto-") :]
        tpl = get_object_or_404(PegattoAssessmentTemplate, product=product_key)
        return Response(
            PublicAssessmentTemplateSerializer(tpl).data,
            status=status.HTTP_200_OK,
        )


class PublicCommentListView(_PegattoPublicReadMixin, APIView):
    """Return nested published comment tree for a published post with emails masked."""

    def get(self, request, post_slug, *args, **kwargs):
        comments = PegattoComment.objects.filter(
            post__slug=post_slug,
            post__status="published",
            status="published",
        ).order_by("created_at", "id")
        return Response(build_public_comment_tree(comments), status=status.HTTP_200_OK)


class PublicCommentCreateView(_PegattoPublicWriteMixin, APIView):
    """Create a public blog comment with silent honeypot drop and HTML sanitization."""

    def post(self, request, *args, **kwargs):
        raw_honeypot = (
            request.data.get("website_url")
            if isinstance(request.data, dict)
            else None
        )
        if isinstance(raw_honeypot, str) and raw_honeypot.strip():
            return Response(
                {"success": True, "isSpamDropped": True},
                status=status.HTTP_200_OK,
            )

        serializer = PublicCommentCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _validation_error_response(serializer)

        data = serializer.validated_data
        post = (
            PegattoPost.objects.select_related("author")
            .filter(slug=data["post_slug"], status="published")
            .first()
        )
        if post is None:
            return Response(
                {"success": False, "error": "Target article not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        parent = None
        if data["parent_id"] is not None:
            parent = PegattoComment.objects.filter(pk=data["parent_id"]).first()
            if (
                parent is None
                or parent.post_id != post.pk
                or parent.status != "published"
            ):
                return Response(
                    {
                        "success": False,
                        "error": "The comment you are replying to could not be found.",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        post_author_email = (
            post.author.email.strip().lower()
            if post.author and post.author.email
            else ""
        )
        clean_email = data["commenter_email"]
        is_author = bool(
            (post_author_email and clean_email == post_author_email)
            or clean_email.endswith("@pegatto.in")
        )

        comment = PegattoComment.objects.create(
            post=post,
            parent=parent,
            commenter_name=data["commenter_name"],
            commenter_email=clean_email,
            content=data["content"],
            status="published",
            is_author=is_author,
            likes_count=0,
        )

        _safe_send_notification_email(
            "comment",
            {
                "authorName": comment.commenter_name,
                "authorEmail": clean_email,
                "postTitle": post.title or post.slug,
                "postSlug": post.slug,
                "content": comment.content,
            },
        )
        _safe_trigger_revalidation([f"pegatto:comments:{post.slug}"])

        serialized = serialize_public_comment(
            comment,
            include_replies_key=(parent is None),
            parent_id=str(parent.id) if parent is not None else None,
        )
        return Response(
            {"success": True, "comment": serialized},
            status=status.HTTP_201_CREATED,
        )


class PublicCommentLikeView(_PegattoPublicWriteMixin, APIView):
    """Atomically increment or decrement (floored at 0) likes on a published comment."""

    def post(self, request, pk, *args, **kwargs):
        serializer = PublicCommentLikeSerializer(data=request.data or {})
        if not serializer.is_valid():
            return _validation_error_response(serializer)

        if pk < 1 or pk > 9_223_372_036_854_775_807:
            raise Http404("Comment not found.")

        action = serializer.validated_data["action"]
        with transaction.atomic():
            comment = get_object_or_404(
                PegattoComment,
                pk=pk,
                status="published",
                post__status="published",
            )
            if action == "like":
                PegattoComment.objects.filter(pk=comment.pk).update(
                    likes_count=F("likes_count") + 1
                )
            else:
                PegattoComment.objects.filter(pk=comment.pk).update(
                    likes_count=Greatest(F("likes_count") - 1, Value(0))
                )
            comment.refresh_from_db(fields=["likes_count"])

        return Response(
            {"success": True, "likesCount": comment.likes_count},
            status=status.HTTP_200_OK,
        )


class PublicContactView(_PegattoPublicWriteMixin, APIView):
    """Dispatch contact/product_enquiry leads directly to CRM and notify admins."""

    def post(self, request, *args, **kwargs):
        serializer = PublicContactSerializer(data=request.data)
        if not serializer.is_valid():
            return _validation_error_response(serializer)

        data = serializer.validated_data
        product_key = normalize_product_key(
            raw_product=data["raw_product"],
            interest=data["interest"],
            topic=data["topic"],
        )
        is_enquiry = data["source"] == "product_enquiry"
        event_type = "product_enquiry" if is_enquiry else "contact"
        page_url = data["page_url"] or (
            f"/industries/pegatto-{product_key}" if is_enquiry else "/contact"
        )

        if data["subscribe_to_newsletter"]:
            newsletter_source = (
                "product_enquiry"
                if is_enquiry
                else ("other" if data["source"] == "other" else "contact_form")
            )
            _upsert_newsletter_subscriber(data["email"], data["name"], newsletter_source)

        crm_data = {
            "fullName": data["name"],
            "email": data["email"],
            "phone": data["phone"],
            "countryCode": data["country_code"] or "+91",
            "mobileCountryId": data["mobile_country_id"],
            "companyName": data["company"],
            "productKey": product_key,
            "pageUrl": page_url,
            "source": "product_enquiry" if is_enquiry else "contact_page",
            "topic": data["topic"] or data["interest"] or "General Enquiry",
            "teamSize": data["team_size"],
            "message": data["message"],
        }
        crm_result = send_lead_to_crm(build_crm_lead_payload(event_type, crm_data))
        crm_status = crm_result.get("status_code")
        crm_error = crm_result.get("error")

        if (
            not crm_result.get("success")
            and crm_status is not None
            and 400 <= crm_status < 500
        ):
            return Response(
                {"success": False, "error": crm_error},
                status=status.HTTP_400_BAD_REQUEST,
            )

        crm_lead_id = crm_result.get("crm_lead_id")
        notification_data: dict[str, Any] = {
            "source": "product_enquiry" if is_enquiry else "contact_page",
            "name": data["name"],
            "email": data["email"],
            "phone": data["phone"] or None,
            "countryCode": data["country_code"] or None,
            "company": data["company"],
            "teamSize": data["team_size"],
            "topic": data["topic"] or data["interest"] or None,
            "product": product_key,
            "pageUrl": page_url,
            "message": data["message"],
        }
        if crm_lead_id:
            notification_data["leadId"] = crm_lead_id

        _safe_send_notification_email(event_type, notification_data)

        if crm_result.get("success"):
            _safe_send_visitor_confirmation_email(event_type, notification_data)
            return Response(
                {
                    "success": True,
                    "leadId": crm_lead_id,
                    "lead": {"LeadId": crm_lead_id},
                    "message": "Lead submitted and synced successfully",
                },
                status=status.HTTP_200_OK,
            )

        return Response(
            {"success": False, "error": crm_error or "CRM service unavailable"},
            status=status.HTTP_502_BAD_GATEWAY,
        )


class PublicNewsletterView(_PegattoPublicWriteMixin, APIView):
    """Subscribe or reactivate a newsletter subscriber."""

    def post(self, request, *args, **kwargs):
        serializer = PublicNewsletterSerializer(data=request.data)
        if not serializer.is_valid():
            return _validation_error_response(serializer)

        data = serializer.validated_data
        clean_email = data["email"]
        name = data["name"]
        source = data["source"]

        existing = PegattoNewsletterSubscriber.objects.filter(
            email__iexact=clean_email
        ).first()
        if existing is not None:
            if existing.status == "active":
                return Response(
                    {
                        "success": True,
                        "message": "You're already subscribed to our newsletter!",
                    },
                    status=status.HTTP_200_OK,
                )

            existing.status = "active"
            existing.unsubscribed_at = None
            if name:
                existing.name = name
            existing.save()

            _safe_send_notification_email(
                "newsletter",
                {"email": clean_email, "source": source, "name": name or None},
            )
            return Response(
                {
                    "success": True,
                    "message": "Welcome back! You have re-subscribed to our newsletter.",
                },
                status=status.HTTP_200_OK,
            )

        try:
            with transaction.atomic():
                PegattoNewsletterSubscriber.objects.create(
                    email=clean_email,
                    name=name,
                    status="active",
                    source=source,
                )
        except IntegrityError:
            return Response(
                {
                    "success": True,
                    "message": "You're already subscribed to our newsletter!",
                },
                status=status.HTTP_200_OK,
            )
        _safe_send_notification_email(
            "newsletter",
            {"email": clean_email, "source": source, "name": name or None},
        )
        return Response(
            {
                "success": True,
                "message": "Thank you for subscribing to our newsletter!",
            },
            status=status.HTTP_200_OK,
        )


class PublicAssessmentView(_PegattoPublicWriteMixin, APIView):
    """Save process assessment snapshot and sync lead to Superadmin CRM."""

    def post(self, request, *args, **kwargs):
        serializer = PublicAssessmentSubmitSerializer(data=request.data)
        if not serializer.is_valid():
            return _validation_error_response(serializer)

        data = serializer.validated_data
        crm_payload = build_crm_lead_payload(
            "assessment",
            {
                "fullName": data["full_name"],
                "email": data["email"],
                "phone": data["phone"],
                "countryCode": data["country_code"],
                "companyName": data["company_name"],
                "productKey": data["product_key"],
                "pageUrl": data["page_url"],
                "score": data["score"],
                "maxScore": data["max_score"],
                "band": data["band"],
                "answers": data["answers"],
                "gapFindings": data["gap_findings"],
                "strengths": data["strengths"],
            },
        )
        crm_result = send_lead_to_crm(crm_payload)
        crm_ok = bool(crm_result.get("success"))
        crm_lead_id = crm_result.get("crm_lead_id") or ""
        crm_error = "" if crm_ok else (crm_result.get("error") or "CRM sync failed")

        submission = PegattoAssessmentSubmission.objects.create(
            submitter_name=data["full_name"],
            submitter_email=data["email"],
            submitter_company=data["company_name"],
            submitter_phone=data["phone"],
            country_code=data["country_code"],
            page_url=data["page_url"],
            product=data["product_key"],
            score=data["score"],
            max_score=data["max_score"],
            band=data["band"],
            answers=data["answers"],
            gap_findings=data["gap_findings"],
            strengths=data["strengths"],
            crm_sync_status="synced" if crm_ok else "failed",
            crm_lead_id=crm_lead_id,
            crm_error=crm_error,
        )

        _safe_send_notification_email(
            "assessment",
            {
                "leadId": crm_lead_id or None,
                "submissionId": submission.id,
                "name": data["full_name"],
                "email": data["email"],
                "phone": data["phone"],
                "countryCode": data["country_code"],
                "companyName": data["company_name"],
                "productKey": data["product_key"],
                "pageUrl": data["page_url"],
                "score": data["score"],
                "maxScore": data["max_score"],
                "band": data["band"],
                "gapFindings": data["gap_findings"],
                "strengths": data["strengths"],
            },
        )

        response_body: dict[str, Any] = {
            "success": True,
            "leadId": crm_lead_id or None,
            "submissionId": submission.id,
            "crmLeadId": crm_lead_id or None,
        }
        if not crm_ok:
            response_body["warning"] = "CRM sync queued/failed"
        return Response(response_body, status=status.HTTP_200_OK)


class PublicAssessmentBookDemoView(_PegattoPublicWriteMixin, APIView):
    """Mark matching assessment submission with demo request and send hot alert."""

    def post(self, request, *args, **kwargs):
        serializer = PublicAssessmentBookDemoSerializer(data=request.data)
        if not serializer.is_valid():
            return _validation_error_response(serializer)

        data = serializer.validated_data
        now = timezone.now()
        submission = None
        if data["submission_id"] is not None:
            submission = PegattoAssessmentSubmission.objects.filter(
                pk=data["submission_id"],
                submitter_email__iexact=data["email"],
                product=data["product_key"],
            ).first()
        if submission is None:
            submission = (
                PegattoAssessmentSubmission.objects.filter(
                    submitter_email__iexact=data["email"],
                    product=data["product_key"],
                )
                .order_by("-created_at", "-id")
                .first()
            )

        if submission is not None:
            submission.requested_demo = True
            submission.demo_requested_at = now
            submission.save(
                update_fields=["requested_demo", "demo_requested_at", "updated_at"]
            )

        effective_name = data["name"] or (submission.submitter_name if submission else "")
        effective_phone = data["phone"] or (
            submission.submitter_phone if submission else ""
        )
        effective_country = (
            data["country_code"]
            or (submission.country_code if submission else "")
            or "+91"
        )
        effective_page_url = (
            data["page_url"]
            or (submission.page_url if submission else "")
            or f"/industries/pegatto-{data['product_key']}"
        )
        effective_score = (
            data["score"]
            if data["score"] is not None
            else (submission.score if submission else 0)
        )
        effective_max_score = (
            data["max_score"]
            if data["max_score"] is not None
            else (submission.max_score if submission else 10)
        )
        effective_band = (
            resolve_assessment_band(effective_score, data["band"])
            if data["band"]
            else (
                submission.band
                if submission
                else resolve_assessment_band(effective_score)
            )
        )
        effective_answers = (
            data["answers"]
            if data["answers"] is not None
            else (submission.answers if submission else [])
        )
        effective_gaps = (
            data["gap_findings"]
            if data["gap_findings"] is not None
            else (submission.gap_findings if submission else [])
        )
        effective_strengths = (
            data["strengths"]
            if data["strengths"] is not None
            else (submission.strengths if submission else [])
        )
        demo_iso = now.isoformat().replace("+00:00", "Z")

        crm_payload = build_crm_lead_payload(
            "assessment_demo",
            {
                "fullName": effective_name or data["company_name"],
                "email": data["email"],
                "phone": effective_phone,
                "countryCode": effective_country,
                "companyName": data["company_name"],
                "productKey": data["product_key"],
                "pageUrl": effective_page_url,
                "score": effective_score,
                "maxScore": effective_max_score,
                "band": effective_band,
                "answers": effective_answers,
                "gapFindings": effective_gaps,
                "strengths": effective_strengths,
                "requested_demo": True,
                "demo_requested_at": demo_iso,
            },
            submitted_at=demo_iso,
        )
        _run_safely("Assessment book-demo CRM sync", send_lead_to_crm, crm_payload)

        notification_data: dict[str, Any] = {
            "leadId": (
                (submission.crm_lead_id or None) if submission else data["lead_id"]
            ),
            "submissionId": submission.id if submission else None,
            "name": effective_name or "Prospective Client",
            "email": data["email"],
            "phone": effective_phone,
            "countryCode": effective_country,
            "companyName": data["company_name"],
            "productKey": data["product_key"],
            "pageUrl": effective_page_url,
            "score": effective_score,
            "maxScore": effective_max_score,
            "band": effective_band,
            "gapFindings": effective_gaps,
        }
        _safe_send_notification_email("assessment_demo", notification_data)
        _safe_send_visitor_confirmation_email("assessment_demo", notification_data)

        return Response(
            {"success": True, "message": "Demo request received"},
            status=status.HTTP_200_OK,
        )


class PublicPartnerRegisterView(_PegattoPublicWriteMixin, APIView):
    """Validate partner registration, dispatch to CRM, and send confirmation + admin alerts."""

    def post(self, request, *args, **kwargs):
        serializer = PublicPartnerRegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return _validation_error_response(serializer)

        data = serializer.validated_data
        page_url = "/partners/register"
        resolved_company = data["company"] or data["partner_type"]
        message = f"Partner Program Registration — Partner Type: {data['partner_type']}"

        crm_payload = build_crm_lead_payload(
            "partner_registration",
            {
                "fullName": data["name"],
                "email": data["email"],
                "phone": data["phone"],
                "countryCode": data["country_code"],
                "mobileCountryId": data["mobile_country_id"],
                "companyName": resolved_company,
                "pageUrl": page_url,
                "partnerType": data["partner_type"],
                "agreedToContact": True,
                "message": message,
            },
        )
        crm_result = send_lead_to_crm(crm_payload)

        crm_status = crm_result.get("status_code")
        if (
            not crm_result.get("success")
            and crm_status is not None
            and 400 <= crm_status < 500
        ):
            return Response(
                {"success": False, "error": crm_result.get("error")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        notification_data: dict[str, Any] = {
            "name": data["name"],
            "email": data["email"],
            "phone": data["phone"],
            "countryCode": data["country_code"],
            "partnerType": data["partner_type"],
            "pageUrl": page_url,
        }
        if data["company"]:
            notification_data["company"] = data["company"]

        _safe_send_partner_confirmation_email(notification_data)
        _safe_send_notification_email("partner_registration", notification_data)

        if crm_result.get("success"):
            return Response(
                {"success": True, "leadId": crm_result.get("crm_lead_id")},
                status=status.HTTP_200_OK,
            )
        return Response(
            {
                "success": True,
                "leadId": None,
                "warning": "CRM sync queued/failed",
            },
            status=status.HTTP_200_OK,
        )


def _serialize_public_schema_doc(
    obj: PegattoPage | PegattoProductPage,
    schema: dict[str, Any],
    *,
    include_display_order: bool = False,
    media_map: dict[int, PegattoMedia] | None = None,
) -> dict[str, Any]:
    """Serialize a PegattoPage or PegattoProductPage into the native public payload."""
    content = obj.content if isinstance(obj.content, dict) else {}
    resolved_media = resolve_content_media_map(
        schema, content, media_by_id=media_map
    )
    payload: dict[str, Any] = {
        "slug": obj.slug,
        "title": obj.title,
        "updated_at": obj.updated_at.isoformat(),
        "content": content,
        "resolved_media": resolved_media,
    }
    if include_display_order:
        payload["display_order"] = obj.display_order
    return payload


class PublicPageDetailView(_PegattoPublicReadMixin, APIView):
    """Return a single global PegattoPage document with resolved_media."""

    def get(self, request, slug, *args, **kwargs):
        page = get_object_or_404(PegattoPage, slug=slug)
        try:
            schema = get_page_schema(page.slug)
        except KeyError as exc:
            raise Http404("Page schema not found.") from exc
        return Response(
            _serialize_public_schema_doc(page, schema),
            status=status.HTTP_200_OK,
        )


class PublicProductPageListView(_PegattoPublicReadMixin, APIView):
    """Return all PegattoProductPage items ordered by display_order with bulk media resolution."""

    def get(self, request, *args, **kwargs):
        products = list(
            PegattoProductPage.objects.all().order_by("display_order", "id")
        )
        all_media_ids: set[int] = set()
        for product in products:
            all_media_ids.update(
                collect_media_ids(PRODUCT_PAGE_SCHEMA, product.content or {})
            )
        media_map = (
            PegattoMedia.objects.in_bulk(all_media_ids) if all_media_ids else {}
        )
        payload = [
            _serialize_public_schema_doc(
                product,
                PRODUCT_PAGE_SCHEMA,
                include_display_order=True,
                media_map=media_map,
            )
            for product in products
        ]
        return Response(payload, status=status.HTTP_200_OK)


class PublicProductPageDetailView(_PegattoPublicReadMixin, APIView):
    """Return a single PegattoProductPage document with resolved_media."""

    def get(self, request, slug, *args, **kwargs):
        product = get_object_or_404(PegattoProductPage, slug=slug)
        return Response(
            _serialize_public_schema_doc(
                product,
                PRODUCT_PAGE_SCHEMA,
                include_display_order=True,
            ),
            status=status.HTTP_200_OK,
        )
