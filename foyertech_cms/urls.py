"""URL routes for foyertech_cms."""

from django.urls import include, path

from foyertech_cms.blog_views import (
    BlogAuthorDetailView,
    BlogAuthorListCreateView,
    BlogCategoryDetailView,
    BlogCategoryListCreateView,
    BlogPostDetailView,
    BlogPostListCreateView,
    BlogTagDetailView,
    BlogTagListCreateView,
)
from foyertech_cms.views import (
    EmailConfigDetailView,
    EmailConfigListCreateView,
    EmailConfigTestView,
    EmailSettingsDetailView,
    IndustryDetailView,
    IndustryListView,
    MediaDetailView,
    MediaListCreateView,
    PageDetailView,
    PageListView,
    SchemaListView,
    ServiceDetailView,
    ServiceListView,
)

app_name = "foyertech_cms"

urlpatterns = [
    path("admin/schemas/", SchemaListView.as_view(), name="admin-schema-list"),
    path("admin/pages/", PageListView.as_view(), name="admin-page-list"),
    path("admin/pages/<slug:slug>/", PageDetailView.as_view(), name="admin-page-detail"),
    path("admin/services/", ServiceListView.as_view(), name="admin-service-list"),
    path(
        "admin/services/<slug:slug>/",
        ServiceDetailView.as_view(),
        name="admin-service-detail",
    ),
    path("admin/industries/", IndustryListView.as_view(), name="admin-industry-list"),
    path(
        "admin/industries/<slug:slug>/",
        IndustryDetailView.as_view(),
        name="admin-industry-detail",
    ),
    path("admin/media/", MediaListCreateView.as_view(), name="admin-media-list"),
    path("admin/media/<int:pk>/", MediaDetailView.as_view(), name="admin-media-detail"),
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
        "admin/blog/categories/",
        BlogCategoryListCreateView.as_view(),
        name="admin-blog-category-list",
    ),
    path(
        "admin/blog/categories/<int:pk>/",
        BlogCategoryDetailView.as_view(),
        name="admin-blog-category-detail",
    ),
    path(
        "admin/blog/tags/",
        BlogTagListCreateView.as_view(),
        name="admin-blog-tag-list",
    ),
    path(
        "admin/blog/tags/<int:pk>/",
        BlogTagDetailView.as_view(),
        name="admin-blog-tag-detail",
    ),
    path(
        "admin/blog/authors/",
        BlogAuthorListCreateView.as_view(),
        name="admin-blog-author-list",
    ),
    path(
        "admin/blog/authors/<int:pk>/",
        BlogAuthorDetailView.as_view(),
        name="admin-blog-author-detail",
    ),
    path(
        "admin/blog/posts/",
        BlogPostListCreateView.as_view(),
        name="admin-blog-post-list",
    ),
    path(
        "admin/blog/posts/<int:pk>/",
        BlogPostDetailView.as_view(),
        name="admin-blog-post-detail",
    ),
    path("public/", include("foyertech_cms.public_urls")),
]
