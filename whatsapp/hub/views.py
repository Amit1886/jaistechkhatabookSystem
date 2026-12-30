"""
whatsapp.hub.views
==================
Hub Management API views.

All endpoints:
  - Require login (login_required / IsAuthenticated)
  - Enforce owner == request.user (tenant isolation)
  - Never return credentials
  - Rate-limited at the Django view level via cache throttling

Endpoints (all under /api/v1/whatsapp/hub/):
  GET   providers/                         — list registered providers + capabilities
  GET   configs/                           — list owner's WhatsApp accounts (safe view)
  GET   configs/<uuid>/status/             — live connection status
  GET   configs/<uuid>/capabilities/       — provider capability list
  POST  configs/<uuid>/test/               — validate configuration (no network)
  POST  configs/<uuid>/healthcheck/        — live connectivity probe
  POST  configs/<uuid>/activate/           — atomically activate this provider
  POST  configs/<uuid>/pause/              — pause this provider (keep connected)
  POST  configs/<uuid>/deactivate/         — deactivate + disconnect
  GET   audit/                             — view switch audit log
"""
from __future__ import annotations

import logging

from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.http import require_http_methods

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from whatsapp.hub.registry import list_registered_providers, get_adapter_class_or_none
from whatsapp.hub.serializers import (
    ConnectionStatusSerializer,
    ProviderSwitchLogSerializer,
    RegisteredProviderSerializer,
    WhatsAppAccountHubSerializer,
)
from whatsapp.hub.switch_service import (
    activate_provider,
    deactivate_provider,
    get_hub_adapter_for_account,
)
from whatsapp.models import ProviderSwitchLog, WhatsAppAccount

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Rate-limit helper (per-user, per-view)
# ---------------------------------------------------------------------------

def _check_rate_limit(user_id, action: str, limit: int = 10, window: int = 60) -> bool:
    """Return True if request is within rate limit, False if exceeded."""
    key = f"wa:hub:rl:{action}:{user_id}:{int(__import__('time').time()) // window}"
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=window)
        count = 1
    return count <= limit


def _rate_limited_response() -> Response:
    return Response(
        {"ok": False, "error": "rate_limited", "message": "Too many requests. Please slow down."},
        status=429,
    )


# ---------------------------------------------------------------------------
# GET /api/v1/whatsapp/hub/providers/
# ---------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def hub_providers_list(request):
    """
    List all registered provider adapters with their capabilities.
    Does NOT reveal credential configuration.
    """
    providers = []
    for key in list_registered_providers():
        adapter_cls = get_adapter_class_or_none(key)
        if adapter_cls:
            providers.append({
                "provider_key": key,
                "display_name": adapter_cls.display_name,
                "capabilities": sorted(c.value for c in adapter_cls.capabilities),
                "is_registered": True,
            })
    serializer = RegisteredProviderSerializer(providers, many=True)
    return Response({"ok": True, "providers": serializer.data})


# ---------------------------------------------------------------------------
# GET /api/v1/whatsapp/hub/configs/
# ---------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def hub_configs_list(request):
    """List all WhatsApp accounts for the authenticated user (tenant-scoped)."""
    accounts = (
        WhatsAppAccount.objects.filter(owner=request.user)
        .order_by("-is_active_provider", "-created_at")
    )
    serializer = WhatsAppAccountHubSerializer(accounts, many=True)
    return Response({"ok": True, "configs": serializer.data})


# ---------------------------------------------------------------------------
# GET /api/v1/whatsapp/hub/configs/<uuid>/status/
# ---------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def hub_config_status(request, account_id):
    """Return the stored (non-live) status of an account. Fast — no network call."""
    account = get_object_or_404(WhatsAppAccount, id=account_id, owner=request.user)
    serializer = WhatsAppAccountHubSerializer(account)
    return Response({"ok": True, "config": serializer.data})


# ---------------------------------------------------------------------------
# GET /api/v1/whatsapp/hub/configs/<uuid>/capabilities/
# ---------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def hub_config_capabilities(request, account_id):
    """Return the capability list for this provider."""
    account = get_object_or_404(WhatsAppAccount, id=account_id, owner=request.user)
    try:
        adapter = get_hub_adapter_for_account(account)
        caps = sorted(c.value for c in adapter.capabilities)
    except Exception:
        caps = []
    return Response({
        "ok": True,
        "account_id": str(account.id),
        "provider": account.provider,
        "capabilities": caps,
    })


# ---------------------------------------------------------------------------
# POST /api/v1/whatsapp/hub/configs/<uuid>/test/
# ---------------------------------------------------------------------------

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def hub_config_test(request, account_id):
    """
    Validate provider configuration (no network call).
    Returns ok=True if all required credentials are present.
    """
    if not _check_rate_limit(request.user.id, "test", limit=20, window=60):
        return _rate_limited_response()

    account = get_object_or_404(WhatsAppAccount, id=account_id, owner=request.user)
    try:
        adapter = get_hub_adapter_for_account(account)
        result = adapter.validate_configuration()
    except KeyError:
        return Response({"ok": False, "error": "unregistered_provider",
                         "message": f"No adapter for provider '{account.provider}'."}, status=400)
    except Exception:
        return Response({"ok": False, "error": "adapter_error",
                         "message": "Failed to initialise adapter."}, status=500)

    return Response({
        "ok": result.ok,
        "status_code": result.status_code,
        "message": result.response_text,
    }, status=200 if result.ok else 400)


# ---------------------------------------------------------------------------
# POST /api/v1/whatsapp/hub/configs/<uuid>/healthcheck/
# ---------------------------------------------------------------------------

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def hub_config_healthcheck(request, account_id):
    """Run a live connectivity probe and update stored health-check fields."""
    if not _check_rate_limit(request.user.id, "healthcheck", limit=5, window=60):
        return _rate_limited_response()

    account = get_object_or_404(WhatsAppAccount, id=account_id, owner=request.user)
    try:
        adapter  = get_hub_adapter_for_account(account)
        hc       = adapter.health_check()
        conn_st  = adapter.get_connection_status()
    except KeyError:
        return Response({"ok": False, "error": "unregistered_provider"}, status=400)
    except Exception:
        return Response({"ok": False, "error": "adapter_error"}, status=500)

    # Persist health-check result (non-sensitive metadata only)
    from django.utils import timezone
    account.last_health_check_at = timezone.now()
    account.health_check_detail  = (conn_st.detail or "")[:500]
    if hc.ok and account.status not in {
        WhatsAppAccount.Status.ACTIVE,
        WhatsAppAccount.Status.CONNECTED,
    }:
        account.status = WhatsAppAccount.Status.CONNECTED
    elif not hc.ok and account.status == WhatsAppAccount.Status.CONNECTED:
        account.status = WhatsAppAccount.Status.ERROR
    account.save(update_fields=["last_health_check_at", "health_check_detail", "status", "updated_at"])

    return Response({
        "ok": hc.ok,
        "status_code": hc.status_code,
        "connected": conn_st.connected,
        "status_label": conn_st.status_label,
        "detail": conn_st.detail,
        "response_preview": (hc.response_text or "")[:300],
    })


# ---------------------------------------------------------------------------
# POST /api/v1/whatsapp/hub/configs/<uuid>/activate/
# ---------------------------------------------------------------------------

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def hub_config_activate(request, account_id):
    """Atomically activate this provider as the sole active-for-sending provider."""
    if not _check_rate_limit(request.user.id, "activate", limit=5, window=60):
        return _rate_limited_response()

    account    = get_object_or_404(WhatsAppAccount, id=account_id, owner=request.user)
    dry_run    = str(request.data.get("dry_run") or request.GET.get("dry_run") or "").lower() in {"1", "true", "yes"}
    idem_key   = (request.data.get("idempotency_key") or "").strip() or None

    result = activate_provider(
        target_account=account,
        requested_by=request.user,
        idempotency_key=idem_key,
        dry_run=dry_run,
    )

    status_code = 200 if result.ok else (409 if result.error == "concurrent_switch" else 400)
    return Response({
        "ok":                  result.ok,
        "message":             result.message,
        "error":               result.error,
        "previous_account_id": result.previous_account_id,
        "new_account_id":      result.new_account_id,
        "idempotency_key":     result.idempotency_key,
        "dry_run":             dry_run,
    }, status=status_code)


# ---------------------------------------------------------------------------
# POST /api/v1/whatsapp/hub/configs/<uuid>/pause/
# ---------------------------------------------------------------------------

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def hub_config_pause(request, account_id):
    """Pause this provider (stop sending, keep configured & connected)."""
    if not _check_rate_limit(request.user.id, "pause", limit=10, window=60):
        return _rate_limited_response()

    account  = get_object_or_404(WhatsAppAccount, id=account_id, owner=request.user)
    idem_key = (request.data.get("idempotency_key") or "").strip() or None

    result = deactivate_provider(
        account=account,
        requested_by=request.user,
        idempotency_key=idem_key,
        pause=True,
    )

    status_code = 200 if result.ok else 400
    return Response({
        "ok":                  result.ok,
        "message":             result.message,
        "error":               result.error,
        "previous_account_id": result.previous_account_id,
        "idempotency_key":     result.idempotency_key,
    }, status=status_code)


# ---------------------------------------------------------------------------
# POST /api/v1/whatsapp/hub/configs/<uuid>/deactivate/
# ---------------------------------------------------------------------------

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def hub_config_deactivate(request, account_id):
    """Deactivate and mark disconnected."""
    if not _check_rate_limit(request.user.id, "deactivate", limit=10, window=60):
        return _rate_limited_response()

    account  = get_object_or_404(WhatsAppAccount, id=account_id, owner=request.user)
    idem_key = (request.data.get("idempotency_key") or "").strip() or None

    result = deactivate_provider(
        account=account,
        requested_by=request.user,
        idempotency_key=idem_key,
        pause=False,
    )

    return Response({
        "ok":                  result.ok,
        "message":             result.message,
        "error":               result.error,
        "previous_account_id": result.previous_account_id,
        "idempotency_key":     result.idempotency_key,
    }, status=200 if result.ok else 400)


# ---------------------------------------------------------------------------
# GET /api/v1/whatsapp/hub/audit/
# ---------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def hub_audit_log(request):
    """
    Return the provider switch audit log for this user.
    Paginated (default 50 per page).
    """
    limit  = min(int(request.GET.get("limit",  50)), 200)
    offset = max(int(request.GET.get("offset",  0)),   0)

    qs = (
        ProviderSwitchLog.objects.filter(owner=request.user)
        .select_related("from_account", "to_account", "initiated_by")
        .order_by("-created_at")[offset : offset + limit]
    )

    serializer = ProviderSwitchLogSerializer(qs, many=True)
    total      = ProviderSwitchLog.objects.filter(owner=request.user).count()

    return Response({
        "ok":     True,
        "total":  total,
        "offset": offset,
        "limit":  limit,
        "results": serializer.data,
    })
