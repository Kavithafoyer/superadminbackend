"""Public URL routes for pegatto_cms (mounted at api/pegatto-cms/public/)."""

from django.urls import path

from pegatto_cms.public_views import (
    PublicAssessmentBookDemoView,
    PublicAssessmentTemplateDetailView,
    PublicAssessmentView,
    PublicCategoryListView,
    PublicCommentCreateView,
    PublicCommentLikeView,
    PublicCommentListView,
    PublicContactView,
    PublicLandingPageDetailView,
    PublicLandingPageListView,
    PublicNewsletterView,
    PublicPageDetailView,
    PublicPartnerRegisterView,
    PublicPostDetailView,
    PublicPostListView,
    PublicProductDemoListView,
    PublicProductPageDetailView,
    PublicProductPageListView,
    PublicTagListView,
)

urlpatterns = [
    path("pages/<slug:slug>/", PublicPageDetailView.as_view(), name="public-page-detail"),
    path(
        "product-pages/",
        PublicProductPageListView.as_view(),
        name="public-product-page-list",
    ),
    path(
        "product-pages/<slug:slug>/",
        PublicProductPageDetailView.as_view(),
        name="public-product-page-detail",
    ),
    path("posts/", PublicPostListView.as_view(), name="public-post-list"),
    path("posts/<slug:slug>/", PublicPostDetailView.as_view(), name="public-post-detail"),
    path(
        "landing-pages/",
        PublicLandingPageListView.as_view(),
        name="public-landing-page-list",
    ),
    path(
        "landing-pages/<str:industry>/<slug:slug>/",
        PublicLandingPageDetailView.as_view(),
        name="public-landing-page-detail",
    ),
    path(
        "product-demos/",
        PublicProductDemoListView.as_view(),
        name="public-product-demo-list",
    ),
    path(
        "categories/",
        PublicCategoryListView.as_view(),
        name="public-category-list",
    ),
    path("tags/", PublicTagListView.as_view(), name="public-tag-list"),
    path(
        "assessment-templates/<str:product>/",
        PublicAssessmentTemplateDetailView.as_view(),
        name="public-assessment-template-detail",
    ),
    path("comments/", PublicCommentCreateView.as_view(), name="public-comment-create"),
    path(
        "comments/<int:pk>/like/",
        PublicCommentLikeView.as_view(),
        name="public-comment-like",
    ),
    path(
        "comments/<slug:post_slug>/",
        PublicCommentListView.as_view(),
        name="public-comment-list",
    ),
    path("contact/", PublicContactView.as_view(), name="public-contact"),
    path("newsletter/", PublicNewsletterView.as_view(), name="public-newsletter"),
    path("assessment/", PublicAssessmentView.as_view(), name="public-assessment"),
    path(
        "assessment/book-demo/",
        PublicAssessmentBookDemoView.as_view(),
        name="public-assessment-book-demo",
    ),
    path(
        "partners/register/",
        PublicPartnerRegisterView.as_view(),
        name="public-partner-register",
    ),
]
