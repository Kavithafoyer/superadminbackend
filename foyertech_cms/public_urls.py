"""Public URL routes for foyertech_cms."""

from django.urls import path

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
]
