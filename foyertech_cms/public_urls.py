"""Public URL routes for foyertech_cms."""

from django.urls import path

from foyertech_cms.blog_public_views import (
    PublicBlogAuthorDetailView,
    PublicBlogAuthorListView,
    PublicBlogCategoryDetailView,
    PublicBlogCategoryListView,
    PublicBlogPostDetailView,
    PublicBlogPostListView,
)
from foyertech_cms.views import (
    PublicContactNotifyView,
    PublicIndustryDetailView,
    PublicIndustryListView,
    PublicPageDetailView,
    PublicServiceDetailView,
    PublicServiceListView,
)

urlpatterns = [
    path(
        "pages/<slug:slug>/",
        PublicPageDetailView.as_view(),
        name="public-page-detail",
    ),
    path(
        "services/",
        PublicServiceListView.as_view(),
        name="public-service-list",
    ),
    path(
        "services/<slug:slug>/",
        PublicServiceDetailView.as_view(),
        name="public-service-detail",
    ),
    path(
        "industries/",
        PublicIndustryListView.as_view(),
        name="public-industry-list",
    ),
    path(
        "industries/<slug:slug>/",
        PublicIndustryDetailView.as_view(),
        name="public-industry-detail",
    ),
    path(
        "contact-notify/",
        PublicContactNotifyView.as_view(),
        name="public-contact-notify",
    ),
    path(
        "blog/posts/",
        PublicBlogPostListView.as_view(),
        name="public-blog-post-list",
    ),
    path(
        "blog/posts/<slug:slug>/",
        PublicBlogPostDetailView.as_view(),
        name="public-blog-post-detail",
    ),
    path(
        "blog/categories/",
        PublicBlogCategoryListView.as_view(),
        name="public-blog-category-list",
    ),
    path(
        "blog/categories/<slug:slug>/",
        PublicBlogCategoryDetailView.as_view(),
        name="public-blog-category-detail",
    ),
    path(
        "blog/authors/",
        PublicBlogAuthorListView.as_view(),
        name="public-blog-author-list",
    ),
    path(
        "blog/authors/<slug:slug>/",
        PublicBlogAuthorDetailView.as_view(),
        name="public-blog-author-detail",
    ),
]
