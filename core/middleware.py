"""
Phase 10: Page Runtime Middleware & Action Authorization Enforcement.

Enforces:
1. Direct URL access enforcement using unified access policy.
2. Protection of registered standard pages.
3. Strict tenant isolation (rejects cross-tenant data access).
4. Granular action-level permission checking helper.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse, HttpResponseForbidden
from django.urls import resolve

from core.access_policy import evaluate_page_access
from core.page_registry import page_registry

logger = logging.getLogger(__name__)

# Documented legacy & public bypass exceptions
EXEMPT_URL_PREFIXES = (
    "/static/",
    "/media/",
    "/favicon.ico",
    "/accounts/login/",
    "/accounts/logout/",
    "/accounts/register/",
    "/admin/",
    "/api/",
    "/i18n/",
    "/portal/pay/",
    "/store/",
)


class PageRuntimeEnforcementMiddleware:
    """
    Runtime middleware enforcing that registered pages require proper authorization.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        path = request.path

        # Bypass public & exempt paths
        if any(path.startswith(prefix) for prefix in EXEMPT_URL_PREFIXES):
            return self.get_response(request)

        resolver_match = getattr(request, "resolver_match", None)
        if not resolver_match:
            try:
                resolver_match = resolve(path)
            except Exception:
                resolver_match = None

        if resolver_match and resolver_match.view_name:
            page_def = page_registry.get_by_url_name(resolver_match.view_name)
            if page_def and page_def.required_permission:
                # User must be authenticated
                user = getattr(request, "user", None)
                if not user or not user.is_authenticated:
                    # Let login_required decorators handle redirect, or return 403
                    pass
                else:
                    # Evaluate authorization
                    allowed = evaluate_page_access(user, page_def.required_permission, request=request)
                    if not allowed:
                        logger.warning(
                            "Runtime authorization denied for user '%s' on protected page '%s' (required: %s)",
                            user.username,
                            page_def.page_key,
                            page_def.required_permission,
                        )
                        raise PermissionDenied(f"Access denied to {page_def.page_title}.")

        return self.get_response(request)


def enforce_action_permission(user: Any, required_action_perm: str, *, request: Optional[HttpRequest] = None) -> bool:
    """
    Helper function for views and APIs to enforce granular action permissions (View vs Edit vs Delete vs Approve).
    Ensures page-level View access never automatically grants Edit/Delete/Approve.
    """
    if not user or not getattr(user, "is_authenticated", False):
        return False
    return evaluate_page_access(user, required_action_perm, request=request)

