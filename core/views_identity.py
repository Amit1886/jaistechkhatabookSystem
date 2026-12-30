from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_GET

from core.services.business_context import authorize_user_permission, get_owner_from_request
from core.services.identity_service import CentralIdentityService

_IDENTITY_PERM_MAP = {
    "invoice": ("billing_view", "orders_view"),
    "sales_invoice": ("billing_view", "orders_view"),
    "order": ("orders_view", "purchase_orders_view", "billing_view"),
    "purchase_order": ("purchase_orders_view", "orders_view"),
    "sales_order": ("orders_view", "billing_view"),
    "party": ("suppliers_view", "crm_view", "billing_view"),
    "supplier": ("suppliers_view",),
    "customer": ("crm_view", "billing_view", "suppliers_view"),
}


@login_required
@require_GET
def document_relationship_api(request):
    """
    Tenant-safe & permission-enforced JSON endpoint for document relationship resolution.
    Accepts GET ?type=<doc_type>&id=<doc_id>.
    """
    doc_type = request.GET.get("type", "").strip().lower()
    doc_id = request.GET.get("id", "").strip()

    if not doc_type or not doc_id:
        return JsonResponse({"status": "error", "message": "Missing type or id parameters"}, status=400)

    perm_keys = _IDENTITY_PERM_MAP.get(doc_type)
    if perm_keys is None:
        return JsonResponse({"status": "error", "message": "Unsupported document type."}, status=400)

    allowed, _ = authorize_user_permission(request.user, perm_keys, request=request)
    if not allowed:
        return JsonResponse({"status": "forbidden", "message": "Permission denied."}, status=403)

    try:
        doc_id_val = int(doc_id)
        if doc_id_val <= 0:
            return JsonResponse({"status": "error", "message": "Invalid document id."}, status=400)
    except (ValueError, TypeError):
        return JsonResponse({"status": "error", "message": "Invalid document id."}, status=400)

    owner = get_owner_from_request(request)
    is_super = bool(getattr(request.user, "is_superuser", False))

    relationships = CentralIdentityService.get_document_source_relationships(
        doc_type=doc_type,
        doc_id=doc_id_val,
        owner=owner,
        allow_superuser=is_super,
    )

    if not relationships.get("current"):
        return JsonResponse({
            "status": "error",
            "message": "Document not found or access denied.",
        }, status=404)

    return JsonResponse({
        "status": "success",
        "doc_type": doc_type,
        "doc_id": doc_id_val,
        "relationships": relationships,
    })
