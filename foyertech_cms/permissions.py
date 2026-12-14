"""Permission classes for foyertech_cms admin and public endpoints."""

import hmac
import logging
import os

from django.conf import settings
from rest_framework.permissions import BasePermission

logger = logging.getLogger(__name__)


class FoyertechCmsAdminPermission(BasePermission):
    """Allow access only to authenticated SuperAdmin users (non-partner accounts)."""

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        return bool(
            user
            and user.is_authenticated
            and not getattr(user, "Partner_Id", None)
        )


class FoyertechCmsPublicApiKeyPermission(BasePermission):
    """Require X-Foyertech-CMS-Key matching FOYERTECH_CMS_API_KEY (fail-closed in prod)."""

    def has_permission(self, request, view):
        expected = (os.getenv("FOYERTECH_CMS_API_KEY") or "").strip()
        if not expected:
            if settings.DEBUG:
                logger.warning(
                    "FOYERTECH_CMS_API_KEY is unset; allowing public CMS request because DEBUG=True."
                )
                return True
            return False

        provided = (
            request.headers.get("X-Foyertech-CMS-Key")
            or request.META.get("HTTP_X_FOYERTECH_CMS_KEY")
            or ""
        )
        return hmac.compare_digest(provided, expected)
