import hmac
from django.conf import settings
from rest_framework.permissions import BasePermission


class OptionalAPIKeyPermission(BasePermission):
    """Enforce X-API-Key header when API_ACCESS_KEY is configured in environment."""

    def has_permission(self, request, view) -> bool:
        configured_key = getattr(settings, "API_ACCESS_KEY", "")
        if not configured_key:
            return True
        provided = request.headers.get("X-API-Key", "")
        if not provided:
            return False
        return hmac.compare_digest(provided, configured_key)
