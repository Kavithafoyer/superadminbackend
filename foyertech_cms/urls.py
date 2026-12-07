"""URL routes for foyertech_cms."""

from django.urls import path

from foyertech_cms.views import (
    EmailConfigDetailView,
    EmailConfigListCreateView,
    EmailConfigTestView,
    MediaDetailView,
    MediaListCreateView,
)

app_name = "foyertech_cms"

urlpatterns = [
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
]
