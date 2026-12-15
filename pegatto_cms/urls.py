"""Admin URL routes for pegatto_cms (mounted at <str:tenant_name>/pegatto-cms/)."""

from django.urls import path

from pegatto_cms.views import (
    AssessmentSubmissionDetailView,
    AssessmentSubmissionListView,
    AssessmentTemplateDetailView,
    AssessmentTemplateListCreateView,
    AuthorDetailView,
    AuthorListCreateView,
    CategoryDetailView,
    CategoryListCreateView,
    CommentDeleteView,
    CommentReplyView,
    CommentsOverviewView,
    CommentStatusUpdateView,
    CommentThreadView,
    EmailConfigDetailView,
    EmailConfigListCreateView,
    EmailConfigTestView,
    EmailSettingsDetailView,
    LandingPageDetailView,
    LandingPageListCreateView,
    MediaDetailView,
    MediaListCreateView,
    NewsletterSubscriberDetailView,
    NewsletterSubscriberListCreateView,
    PageDetailView,
    PageListView,
    PostDetailView,
    PostListCreateView,
    ProductDemoDetailView,
    ProductDemoListCreateView,
    ProductPageDetailView,
    ProductPageListView,
    SchemaListView,
    TagDetailView,
    TagListCreateView,
)

app_name = "pegatto_cms"

urlpatterns = [
    path("admin/schemas/", SchemaListView.as_view(), name="admin-schema-list"),
    path("admin/pages/", PageListView.as_view(), name="admin-page-list"),
    path("admin/pages/<slug:slug>/", PageDetailView.as_view(), name="admin-page-detail"),
    path(
        "admin/product-pages/",
        ProductPageListView.as_view(),
        name="admin-product-page-list",
    ),
    path(
        "admin/product-pages/<slug:slug>/",
        ProductPageDetailView.as_view(),
        name="admin-product-page-detail",
    ),
    path("admin/media/", MediaListCreateView.as_view(), name="admin-media-list"),
    path("admin/media/<int:pk>/", MediaDetailView.as_view(), name="admin-media-detail"),
    path("admin/authors/", AuthorListCreateView.as_view(), name="admin-author-list"),
    path(
        "admin/authors/<int:pk>/",
        AuthorDetailView.as_view(),
        name="admin-author-detail",
    ),
    path(
        "admin/categories/",
        CategoryListCreateView.as_view(),
        name="admin-category-list",
    ),
    path(
        "admin/categories/<int:pk>/",
        CategoryDetailView.as_view(),
        name="admin-category-detail",
    ),
    path("admin/tags/", TagListCreateView.as_view(), name="admin-tag-list"),
    path("admin/tags/<int:pk>/", TagDetailView.as_view(), name="admin-tag-detail"),
    path("admin/posts/", PostListCreateView.as_view(), name="admin-post-list"),
    path("admin/posts/<int:pk>/", PostDetailView.as_view(), name="admin-post-detail"),
    path(
        "admin/landing-pages/",
        LandingPageListCreateView.as_view(),
        name="admin-landing-page-list",
    ),
    path(
        "admin/landing-pages/<int:pk>/",
        LandingPageDetailView.as_view(),
        name="admin-landing-page-detail",
    ),
    path(
        "admin/product-demos/",
        ProductDemoListCreateView.as_view(),
        name="admin-product-demo-list",
    ),
    path(
        "admin/product-demos/<int:pk>/",
        ProductDemoDetailView.as_view(),
        name="admin-product-demo-detail",
    ),
    path(
        "admin/assessment-templates/",
        AssessmentTemplateListCreateView.as_view(),
        name="admin-assessment-template-list",
    ),
    path(
        "admin/assessment-templates/<int:pk>/",
        AssessmentTemplateDetailView.as_view(),
        name="admin-assessment-template-detail",
    ),
    path(
        "admin/email-configs/",
        EmailConfigListCreateView.as_view(),
        name="admin-email-config-list",
    ),
    path(
        "admin/email-configs/<int:pk>/",
        EmailConfigDetailView.as_view(),
        name="admin-email-config-detail",
    ),
    path(
        "admin/email-configs/<int:pk>/test/",
        EmailConfigTestView.as_view(),
        name="admin-email-config-test",
    ),
    path(
        "admin/email-settings/",
        EmailSettingsDetailView.as_view(),
        name="admin-email-settings",
    ),
    path(
        "admin/comments/overview/",
        CommentsOverviewView.as_view(),
        name="admin-comment-overview",
    ),
    path(
        "admin/comments/thread/<int:post_id>/",
        CommentThreadView.as_view(),
        name="admin-comment-thread",
    ),
    path(
        "admin/comments/reply/",
        CommentReplyView.as_view(),
        name="admin-comment-reply",
    ),
    path(
        "admin/comments/<int:pk>/status/",
        CommentStatusUpdateView.as_view(),
        name="admin-comment-status",
    ),
    path(
        "admin/comments/<int:pk>/",
        CommentDeleteView.as_view(),
        name="admin-comment-detail",
    ),
    path(
        "admin/newsletter-subscribers/",
        NewsletterSubscriberListCreateView.as_view(),
        name="admin-newsletter-subscriber-list",
    ),
    path(
        "admin/newsletter-subscribers/<int:pk>/",
        NewsletterSubscriberDetailView.as_view(),
        name="admin-newsletter-subscriber-detail",
    ),
    path(
        "admin/assessment-submissions/",
        AssessmentSubmissionListView.as_view(),
        name="admin-assessment-submission-list",
    ),
    path(
        "admin/assessment-submissions/<int:pk>/",
        AssessmentSubmissionDetailView.as_view(),
        name="admin-assessment-submission-detail",
    ),
]
