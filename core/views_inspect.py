"""
Tenant-Safe Global Inspection HTTP Endpoints (Phase 11A Foundation).

Exposes:
- GET /api/inspect/preview/<entity_type>/<entity_id>/
- GET /api/inspect/history/<entity_type>/<entity_id>/
- GET /api/inspect/detail/<entity_type>/<entity_id>/
- GET /portal/api/inspect/<mode>/<entity_type>/<entity_id>/
"""
from __future__ import annotations

import logging

from django.http import JsonResponse
from django.views.decorators.http import require_GET

from core.services.entity_inspector_service import (
    EntityInspectorService,
    InspectNotFound,
    InspectPermissionDenied,
    UnsupportedEntityType,
)
from portal.decorators import portal_login_required

logger = logging.getLogger(__name__)


def _parse_positive_int(raw_id: str) -> int:
    val = int(str(raw_id).strip())
    if val <= 0:
        raise ValueError("Non-positive ID")
    return val


def _handle_erp_inspect(request, *, mode: str, entity_type: str, entity_id: str) -> JsonResponse:
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return JsonResponse({"status": "error", "message": "Authentication required."}, status=401)

    try:
        parsed_id = _parse_positive_int(entity_id)
    except (ValueError, TypeError):
        return JsonResponse({"status": "error", "message": "Invalid record identifier."}, status=400)

    try:
        page = int(request.GET.get("page", 1) or 1)
    except (ValueError, TypeError):
        page = 1

    try:
        payload = EntityInspectorService.inspect_erp(
            user=request.user,
            mode=mode,
            entity_type=entity_type,
            entity_id=parsed_id,
            page=page,
            request=request,
        )
        return JsonResponse(payload, status=200)
    except UnsupportedEntityType:
        return JsonResponse({"status": "error", "message": "Unsupported record type."}, status=400)
    except InspectPermissionDenied:
        return JsonResponse({"status": "error", "message": "Access denied."}, status=403)
    except InspectNotFound:
        return JsonResponse({"status": "error", "message": "Record not found or access denied."}, status=404)
    except Exception:
        logger.exception("Unexpected error during ERP inspection (%s/%s)", mode, entity_type)
        return JsonResponse({"status": "error", "message": "Unable to inspect record."}, status=500)


@require_GET
def inspect_preview_api(request, entity_type: str, entity_id: str):
    return _handle_erp_inspect(request, mode="preview", entity_type=entity_type, entity_id=entity_id)


@require_GET
def inspect_history_api(request, entity_type: str, entity_id: str):
    return _handle_erp_inspect(request, mode="history", entity_type=entity_type, entity_id=entity_id)


@require_GET
def inspect_detail_api(request, entity_type: str, entity_id: str):
    return _handle_erp_inspect(request, mode="detail", entity_type=entity_type, entity_id=entity_id)


@portal_login_required(api=True)
@require_GET
def portal_inspect_api(request, mode: str, entity_type: str, entity_id: str):
    try:
        parsed_id = _parse_positive_int(entity_id)
    except (ValueError, TypeError):
        return JsonResponse({"status": "error", "message": "Invalid record identifier."}, status=400)

    try:
        page = int(request.GET.get("page", 1) or 1)
    except (ValueError, TypeError):
        page = 1

    portal_user = request.portal_user
    portal_perms = getattr(request, "portal_perms", {})

    try:
        payload = EntityInspectorService.inspect_portal(
            portal_user=portal_user,
            portal_perms=portal_perms,
            mode=mode,
            entity_type=entity_type,
            entity_id=parsed_id,
            page=page,
        )
        return JsonResponse(payload, status=200)
    except UnsupportedEntityType:
        return JsonResponse({"status": "error", "message": "Unsupported record type."}, status=400)
    except InspectPermissionDenied:
        return JsonResponse({"status": "error", "message": "Portal access denied."}, status=403)
    except InspectNotFound:
        return JsonResponse({"status": "error", "message": "Record not found or access denied."}, status=404)
    except Exception:
        logger.exception("Unexpected error during portal inspection (%s/%s)", mode, entity_type)
        return JsonResponse({"status": "error", "message": "Unable to inspect record."}, status=500)
