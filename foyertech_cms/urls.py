"""URL routes for foyertech_cms."""

from django.urls import include, path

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
    path("public/", include("foyertech_cms.public_urls")),
]
