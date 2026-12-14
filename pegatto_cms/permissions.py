"""Permission classes for pegatto_cms admin and public endpoints."""

import hmac
import logging
import os

from django.conf import settings
from rest_framework.permissions import BasePermission

logger = logging.getLogger(__name__)


class PegattoCmsAdminPermission(BasePermission):
    """Allow access only to authenticated SuperAdmin users (non-partner accounts)."""

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        return bool(
            user
            and user.is_authenticated
            and not getattr(user, "Partner_Id", None)
        )


class PegattoCmsPublicApiKeyPermission(BasePermission):
    """Require X-Pegatto-CMS-Key matching PEGATTO_CMS_API_KEY (fail-closed in prod)."""

    def has_permission(self, request, view):
        expected = (os.getenv("PEGATTO_CMS_API_KEY") or "").strip()
        if not expected:
            if settings.DEBUG:
                logger.warning(
                    "PEGATTO_CMS_API_KEY is unset; allowing public CMS request because DEBUG=True."
                )
                return True
            return False

        provided = (
            request.headers.get("X-Pegatto-CMS-Key")
            or request.META.get("HTTP_X_PEGATTO_CMS_KEY")
            or ""
        )
        return hmac.compare_digest(provided, expected)
