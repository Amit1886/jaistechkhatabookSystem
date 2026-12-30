from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.urls import reverse
from django.utils import timezone
from django.http import HttpResponse
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.conf import settings
from django.db import transaction
from django.db.models import Q, Count
import json
import hmac
import hashlib
import logging
from decimal import Decimal
import requests
import secrets

# ✅ Import all models properly
from .models import (
    Plan, Subscription, BillingInvoice, PaymentGateway, Payment,
    Order, OrderItem, Warehouse, Stock, ChatMessage, ChatThread,
    Notification, PartyPortal
)
from .forms import CommerceForm, LinkedBillingUserForm   # if used later

from django.contrib.auth import authenticate, login
from django.contrib.auth import get_user_model
from django.utils.crypto import get_random_string
from billing.services import (
    sync_feature_registry,
    get_active_subscription,
    upgrade_subscription,
    get_effective_plan,
)
from billing.models import FeatureRegistry, PlanFeature, SubscriptionHistory
from django.views.decorators.http import require_POST
from khataapp.models import UserProfile as KhataProfile
from billing.models import UserFeatureOverride
from billing.services import ensure_user_feature_overrides

User = get_user_model()

logger = logging.getLogger(__name__)


def _razorpay_credentials(gateway: PaymentGateway) -> tuple[str, str]:
    """Return validated Razorpay credentials, preferring environment values.

    The database fields remain a backwards-compatible fallback for old
    installations, but production credentials should always be configured in
    the deployment environment instead.
    """
    key_id = settings.RAZORPAY_KEY_ID or (gateway.api_key or "").strip()
    key_secret = settings.RAZORPAY_KEY_SECRET or (gateway.api_secret or "").strip()
    mode = settings.RAZORPAY_MODE

    if mode not in {"test", "live"}:
        raise ValueError("RAZORPAY_MODE must be either 'test' or 'live'.")
    if not key_id or not key_secret:
        raise ValueError(
            "Razorpay credentials are missing. Set RAZORPAY_KEY_ID and "
            "RAZORPAY_KEY_SECRET in .env."
        )

    expected_prefix = "rzp_test_" if mode == "test" else "rzp_live_"
    if not key_id.startswith(expected_prefix):
        raise ValueError(
            f"Razorpay is configured for {mode} mode but the key ID does not "
            f"start with {expected_prefix}."
        )
    return key_id, key_secret


def _can_manage_linked_users(user) -> bool:
    """
    Determine whether *user* may manage linked (sub) users.

    Enforcement contract (Step 2C-A / Step 2E-FIX):
      1. Superuser / staff bypasses are system-level and not subject to ABAC.
      2. Admin / Super Admin group membership and the
         ``billing.user.manage_subusers`` permission constitute RBAC allow —
         ABAC is then layered on top to narrow (deny-only).
    """
    if not user or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False) or getattr(user, "is_staff", False):
        return True

    rbac_allowed = False
    try:
        if user.groups.filter(name__in=["Admin", "Super Admin"]).exists():
            rbac_allowed = True
    except Exception:
        pass
    if not rbac_allowed:
        try:
            rbac_allowed = bool(user.has_permission("billing.user.manage_subusers"))
        except Exception:
            pass

    if not rbac_allowed:
        return False

    # ABAC narrowing (can only deny, never grant).  Lazy import to avoid
    # circular dependency between billing and enterprise_control at load time.
    from enterprise_control.abac_service import abac_narrow

    return abac_narrow(rbac_allowed, user, "billing.user.manage_subusers")


def _linked_users_qs(owner):
    if getattr(owner, "is_superuser", False) or getattr(owner, "is_staff", False):
        return User.objects.all().order_by("-date_joined", "-id")
    return User.objects.filter(parent=owner).order_by("-date_joined", "-id")


def _safe_reverse(name: str, args=None, kwargs=None, default: str = "") -> str:
    try:
        return reverse(name, args=args or [], kwargs=kwargs or {})
    except Exception:
        return default or ""


def _build_abs(request, path: str) -> str:
    try:
        return request.build_absolute_uri(path)
    except Exception:
        return path or ""


def _portal_links_for_user(member) -> dict:
    """
    Returns dict of portal/dashboard links based on billing_role_type.
    All are relative URLs (reverse-resolved where possible).
    """
    role_type = (getattr(member, "billing_role_type", "") or "").strip()
    links = {"after_login": []}

    # Default dashboard
    links["after_login"].append({"label": "Main Dashboard", "url": _safe_reverse("accounts:dashboard", default="/accounts/dashboard/")})

    if role_type == "customer":
        links["after_login"].extend(
            [
                {"label": "Customer Portal Dashboard", "url": _safe_reverse("portal:customer_dashboard", default="/portal/customer/dashboard/")},
                {"label": "Customer E-commerce", "url": _safe_reverse("portal:customer_ecommerce_dashboard", default="/portal/customer/ecommerce/")},
                {"label": "Customer Billing", "url": _safe_reverse("portal:customer_billing_dashboard", default="/portal/customer/billing/")},
            ]
        )
    elif role_type == "supplier":
        links["after_login"].extend(
            [
                {"label": "Supplier Portal Dashboard", "url": _safe_reverse("portal:supplier_dashboard", default="/portal/supplier/dashboard/")},
                {"label": "Supplier Purchases", "url": _safe_reverse("portal:supplier_purchases_dashboard", default="/portal/supplier/purchases/")},
                {"label": "Supplier Billing", "url": _safe_reverse("portal:supplier_billing_dashboard", default="/portal/supplier/billing/")},
            ]
        )
    elif role_type == "vendor":
        # If user is linked to a Vendor model that has a subdomain, link to storefront vendor dashboard UI.
        try:
            seller = getattr(member, "seller", None)
            sub = getattr(seller, "subdomain", None) if seller else None
            if sub:
                links["after_login"].append(
                    {"label": "Vendor Dashboard", "url": _safe_reverse("vendor-dashboard-ui", args=[sub])}
                )
        except Exception:
            pass
        links["after_login"].append({"label": "Commerce Dashboard", "url": _safe_reverse("billing:commerce_dashboard", default="/billing/commerce-dashboard/")})
    elif role_type == "field_agent":
        links["after_login"].append({"label": "Field Agents (Manage)", "url": _safe_reverse("khataapp:field_agent_list", default="/khataapp/agents/manage/")})
    elif role_type == "sub_user":
        links["after_login"].append({"label": "Profile / Settings", "url": _safe_reverse("accounts:edit_profile", default="/accounts/dashboard/edit/")})

    return links


def _allowed_links_for_user(request, member) -> dict:
    """
    Like `_portal_links_for_user` but filters to only what the user effectively has access to
    (based on feature gates + permission toggles).
    """
    def can(key: str) -> bool:
        try:
            return bool(member.has_permission(key))
        except Exception:
            return False

    role_type = (getattr(member, "billing_role_type", "") or "").strip()
    links = {"after_login": []}

    # Role router (best default)
    links["after_login"].append(
        {
            "label": "Role Dashboard",
            "url": _safe_reverse("accounts:role_dashboard", default="/accounts/role-dashboard/"),
        }
    )

    # Billing dashboard access
    if can("billing.user.manage_billing") or can("billing.user.view_reports") or getattr(member, "is_staff", False):
        links["after_login"].append(
            {"label": "Billing Dashboard", "url": _safe_reverse("billing:dashboard", default="/billing/dashboard/")}
        )

    if role_type == "customer":
        if can("feature:portal.customer"):
            links["after_login"].append(
                {"label": "Customer Portal Dashboard", "url": _safe_reverse("portal:customer_dashboard", default="/portal/customer/dashboard/")}
            )
            if can("portal.place_orders"):
                links["after_login"].append(
                    {"label": "Customer E-commerce", "url": _safe_reverse("portal:customer_ecommerce_dashboard", default="/portal/customer/ecommerce/")}
                )
            if can("portal.view_invoices") or can("portal.make_payments"):
                links["after_login"].append(
                    {"label": "Customer Billing", "url": _safe_reverse("portal:customer_billing_dashboard", default="/portal/customer/billing/")}
                )

    elif role_type == "supplier":
        if can("feature:portal.supplier"):
            links["after_login"].append(
                {"label": "Supplier Portal Dashboard", "url": _safe_reverse("portal:supplier_dashboard", default="/portal/supplier/dashboard/")}
            )
            if can("feature:commerce.purchase"):
                links["after_login"].append(
                    {"label": "Supplier Purchases", "url": _safe_reverse("portal:supplier_purchases_dashboard", default="/portal/supplier/purchases/")}
                )
            if can("portal.view_invoices") or can("portal.make_payments"):
                links["after_login"].append(
                    {"label": "Supplier Billing", "url": _safe_reverse("portal:supplier_billing_dashboard", default="/portal/supplier/billing/")}
                )

    elif role_type == "vendor":
        # Storefront vendor dashboard if vendor link exists
        try:
            seller = getattr(member, "seller", None)
            sub = getattr(seller, "subdomain", None) if seller else None
            if sub:
                links["after_login"].append({"label": "Vendor Dashboard", "url": _safe_reverse("vendor-dashboard-ui", args=[sub])})
        except Exception:
            pass
        if can("feature:commerce.orders") or can("feature:commerce.inventory"):
            links["after_login"].append(
                {"label": "Commerce Dashboard", "url": _safe_reverse("billing:commerce_dashboard", default="/billing/commerce-dashboard/")}
            )

    elif role_type == "field_agent":
        if can("feature:field.agents"):
            links["after_login"].append(
                {"label": "Field Agent Panel", "url": _safe_reverse("khataapp:field_agent_list", default="/khataapp/agents/manage/")}
            )

    elif role_type == "sub_user":
        links["after_login"].append(
            {"label": "Profile / Settings", "url": _safe_reverse("accounts:edit_profile", default="/accounts/dashboard/edit/")}
        )

    return links


def _member_activity_snapshot(member) -> dict:
    snapshot = {
        "parties": 0,
        "transactions": 0,
        "total_credit": 0.0,
        "total_debit": 0.0,
    }
    try:
        from khataapp.models import Party, Transaction
        from django.db.models import Sum

        parties_qs = Party.objects.filter(owner=member)
        snapshot["parties"] = parties_qs.count()
        tx_qs = Transaction.objects.filter(party__owner=member)
        snapshot["transactions"] = tx_qs.count()

        sums = tx_qs.values("txn_type").annotate(total=Sum("amount"))
        for row in sums:
            if row.get("txn_type") == "credit":
                snapshot["total_credit"] = float(row.get("total") or 0)
            elif row.get("txn_type") == "debit":
                snapshot["total_debit"] = float(row.get("total") or 0)
    except Exception:
        pass
    return snapshot


# ---------------------------------------------------------------------------
# STEP 2B-B: Enterprise RBAC admin UI
#
# Every permission write below is delegated to
# ``enterprise_control.rbac_service`` (Step 2B-A) — the ONE canonical write
# path.  These views never touch ``UserPermissionOverride`` or
# ``UserPermissionGraph`` directly; they only parse/validate the request and
# hand the work to the service.
# ---------------------------------------------------------------------------
_RBAC_EFFECTS = {"allow", "deny", "none"}


def _rbac_target(request, user_id: int):
    """
    Resolve (actor, target_member) for an RBAC write/read.

    The actor must be allowed to manage linked users AND the target must be a
    linked user of the actor — identical gate to ``users_edit``.  A user id
    supplied by the browser is never trusted on its own.
    """
    actor = request.user
    if not _can_manage_linked_users(actor):
        return None, None, JsonResponse(
            {"success": False, "message": "You are not allowed to manage users.", "errors": ["forbidden"]},
            status=403,
        )
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return None, None, JsonResponse(
            {"success": False, "message": "Invalid user id.", "errors": ["invalid_user_id"]},
            status=400,
        )
    if getattr(actor, "is_superuser", False) or getattr(actor, "is_staff", False):
        member = User.objects.filter(id=uid).first()
    else:
        member = User.objects.filter(id=uid, parent=actor).first()
    if member is None:
        return None, None, JsonResponse(
            {"success": False, "message": "User not found.", "errors": ["not_found"]},
            status=404,
        )
    return actor, member, None


def _rbac_seller(member):
    return getattr(member, "seller", None)


def _rbac_payload(member):
    from enterprise_control.rbac_ui import build_rbac_ui_payload

    return build_rbac_ui_payload(member, seller=_rbac_seller(member))


def _rbac_json_body(request) -> dict:
    try:
        data = json.loads((request.body or b"{}").decode("utf-8") or "{}")
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _rbac_changes_from_body(data: dict) -> tuple[dict, str]:
    """
    Parse ``{"changes": [{"key": "...", "effect": "allow|deny|none"}, ...]}``.

    Returns ``(buckets, error)`` where *buckets* is
    ``{"allow": [...], "deny": [...], "none": [...]}`` (de-duplicated, stable).
    """
    raw = data.get("changes")
    if not isinstance(raw, list) or not raw:
        return {}, "no_changes"

    buckets = {"allow": [], "deny": [], "none": []}
    seen = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        key = (item.get("key") or "").strip()
        effect = (item.get("effect") or "").strip().lower()
        if not key or effect not in _RBAC_EFFECTS:
            continue
        token = f"{effect}:{key}"
        if token in seen:
            continue
        seen.add(token)
        buckets[effect].append(key)
    if not any(buckets.values()):
        return {}, "no_valid_changes"
    return buckets, ""


@login_required
def rbac_matrix(request, user_id: int):
    """
    GET  /billing/users/<id>/rbac/matrix/

    Read-only refresh endpoint.  Returns the same payload the page was
    rendered with, so the UI can reconcile after a save without a full reload.
    """
    actor, member, err = _rbac_target(request, user_id)
    if err is not None:
        return err
    payload = _rbac_payload(member)
    return JsonResponse({
        "success": True,
        "message": "",
        "changed": 0,
        "errors": [],
        "matrix": payload,
        "counters": payload.get("counters", {}),
        "user_id": member.id,
    })


@login_required
@require_POST
def rbac_permissions(request, user_id: int):
    """
    POST /billing/users/<id>/rbac/permissions/
    Body: ``{"key": "orders_edit", "effect": "allow|deny|none"}``

    Single-permission control (toggle / checkbox / drag-drop landing).  Always
    routed through ``rbac_service.set_user_permission``.
    """
    actor, member, err = _rbac_target(request, user_id)
    if err is not None:
        return err

    data = _rbac_json_body(request)
    key = (data.get("key") or "").strip()
    effect = (data.get("effect") or "").strip().lower()

    if not key or effect not in _RBAC_EFFECTS:
        return JsonResponse(
            {"success": False, "message": "A permission key and a valid effect are required.",
             "changed": 0, "errors": ["invalid_request"]},
            status=400,
        )

    from enterprise_control.rbac_service import set_user_permission

    try:
        result = set_user_permission(
            member, key, effect, seller=_rbac_seller(member), actor=actor, note="rbac-ui",
        )
    except PermissionDenied:
        return JsonResponse(
            {"success": False, "message": "You are not allowed to modify this user's permissions.",
             "changed": 0, "errors": ["forbidden"]},
            status=403,
        )
    except ValueError as exc:
        return JsonResponse(
            {"success": False, "message": str(exc), "changed": 0, "errors": [str(exc)]},
            status=400,
        )
    except Exception:
        logger.exception("RBAC single permission write failed", extra={"user_id": member.id})
        return JsonResponse(
            {"success": False, "message": "Permission update failed.", "changed": 0, "errors": ["server_error"]},
            status=500,
        )

    payload = _rbac_payload(member)
    return JsonResponse({
        "success": True,
        "message": f"{result.permission}: {result.old_effect} -> {result.new_effect}",
        "changed": 1 if result.changed else 0,
        "errors": [],
        "matrix": payload,
        "counters": payload.get("counters", {}),
        "user_id": member.id,
    })


@login_required
@require_POST
def rbac_bulk(request, user_id: int):
    """
    POST /billing/users/<id>/rbac/bulk/
    Body: ``{"changes": [{"key": "...", "effect": "allow|deny|none"}, ...]}``

    ONE request for the whole selection.  The view wraps every service call in a
    single ``transaction.atomic()`` so a partial failure rolls the whole save
    back — the frontend is never told about a phantom success.
    """
    actor, member, err = _rbac_target(request, user_id)
    if err is not None:
        return err

    data = _rbac_json_body(request)
    buckets, parse_error = _rbac_changes_from_body(data)
    if parse_error:
        return JsonResponse(
            {"success": False, "message": "No valid permission changes were submitted.",
             "changed": 0, "errors": [parse_error]},
            status=400,
        )

    from enterprise_control.rbac_service import bulk_set_user_permissions, reset_user_permissions

    seller = _rbac_seller(member)
    applied = {"allow": 0, "deny": 0, "none": 0}
    requested = sum(len(v) for v in buckets.values())

    try:
        with transaction.atomic():
            for effect in ("allow", "deny"):
                if buckets[effect]:
                    res = bulk_set_user_permissions(
                        member, buckets[effect], effect, seller=seller, actor=actor, note="rbac-ui",
                    )
                    applied[effect] = res.changed
            if buckets["none"]:
                res = reset_user_permissions(
                    member, buckets["none"], seller=seller, actor=actor,
                )
                applied["none"] = res.removed
    except PermissionDenied:
        return JsonResponse(
            {"success": False, "message": "You are not allowed to modify this user's permissions.",
             "changed": 0, "errors": ["forbidden"]},
            status=403,
        )
    except ValueError as exc:
        # Atomic rejection: nothing was written.  Reconcile on the client.
        payload = _rbac_payload(member)
        return JsonResponse(
            {"success": False, "message": str(exc), "changed": 0, "errors": [str(exc)],
             "matrix": payload, "counters": payload.get("counters", {})},
            status=400,
        )
    except Exception:
        logger.exception("RBAC bulk permission write failed", extra={"user_id": member.id})
        return JsonResponse(
            {"success": False, "message": "Bulk permission update failed. No changes were saved.",
             "changed": 0, "errors": ["server_error"]},
            status=500,
        )

    changed = sum(applied.values())
    payload = _rbac_payload(member)
    return JsonResponse({
        "success": True,
        "message": f"{changed} permission change(s) applied ({requested} submitted).",
        "changed": changed,
        "errors": [],
        "applied": applied,
        "matrix": payload,
        "counters": payload.get("counters", {}),
        "user_id": member.id,
    })


@login_required
@require_POST
def rbac_reset(request, user_id: int):
    """
    POST /billing/users/<id>/rbac/reset/
    Body: ``{"keys": ["...", ...]}`` (optional — omitted means "every override")

    Removes explicit override rows so the effective permission falls back to
    the APGS role / inheritance calculation.  Routed through
    ``rbac_service.reset_user_permissions``.
    """
    actor, member, err = _rbac_target(request, user_id)
    if err is not None:
        return err

    data = _rbac_json_body(request)
    keys = data.get("keys")
    if keys is None:
        keys = [r["key"] for r in _rbac_payload(member)["rows"] if r["override_effect"] != "none"]
    if not isinstance(keys, list):
        keys = []
    keys = [(k or "").strip() for k in keys if isinstance(k, str) and k.strip()]

    if not keys:
        return JsonResponse(
            {"success": True, "message": "Nothing to reset.", "changed": 0, "errors": [],
             "matrix": _rbac_payload(member), "user_id": member.id},
        )

    from enterprise_control.rbac_service import reset_user_permissions

    try:
        result = reset_user_permissions(member, keys, seller=_rbac_seller(member), actor=actor)
    except PermissionDenied:
        return JsonResponse(
            {"success": False, "message": "You are not allowed to modify this user's permissions.",
             "changed": 0, "errors": ["forbidden"]},
            status=403,
        )
    except ValueError as exc:
        return JsonResponse(
            {"success": False, "message": str(exc), "changed": 0, "errors": [str(exc)]},
            status=400,
        )
    except Exception:
        logger.exception("RBAC reset failed", extra={"user_id": member.id})
        return JsonResponse(
            {"success": False, "message": "Permission reset failed.", "changed": 0, "errors": ["server_error"]},
            status=500,
        )

    payload = _rbac_payload(member)
    return JsonResponse({
        "success": True,
        "message": f"{result.removed} override(s) removed.",
        "changed": result.removed,
        "errors": [],
        "matrix": payload,
        "counters": payload.get("counters", {}),
        "user_id": member.id,
    })


@login_required
@require_POST
def rbac_role(request, user_id: int):
    """
    POST /billing/users/<id>/rbac/role/
    Body: ``{"role": "supplier", "inherit_from_owner": true}``

    Role / template assignment.  Always routed through
    ``rbac_service.assign_role_template_to_user`` which guarantees the legacy
    fields (permissions_json, billing_role_type, billing_child_role,
    primary_role) and every existing ``UserPermissionOverride`` are preserved.
    """
    actor, member, err = _rbac_target(request, user_id)
    if err is not None:
        return err

    data = _rbac_json_body(request)
    role_key = (data.get("role") or "").strip().lower()
    if not role_key:
        return JsonResponse(
            {"success": False, "message": "A role template key is required.",
             "changed": 0, "errors": ["invalid_request"]},
            status=400,
        )

    inherit = data.get("inherit_from_owner")
    inherit = True if inherit is None else bool(inherit)

    from enterprise_control.rbac_service import assign_role_template_to_user

    try:
        result = assign_role_template_to_user(
            member, role_key, actor=actor, inherit_from_owner=inherit,
        )
    except PermissionDenied:
        return JsonResponse(
            {"success": False, "message": "You are not allowed to assign roles to this user.",
             "changed": 0, "errors": ["forbidden"]},
            status=403,
        )
    except ValueError as exc:
        return JsonResponse(
            {"success": False, "message": str(exc), "changed": 0, "errors": [str(exc)]},
            status=400,
        )
    except Exception:
        logger.exception("RBAC role assignment failed", extra={"user_id": member.id})
        return JsonResponse(
            {"success": False, "message": "Role assignment failed.", "changed": 0, "errors": ["server_error"]},
            status=500,
        )

    payload = _rbac_payload(member)
    return JsonResponse({
        "success": True,
        "message": result.message,
        "changed": 1,
        "errors": [],
        "overrides_preserved": result.overrides_preserved,
        "legacy_fields_untouched": result.legacy_fields_untouched,
        "matrix": payload,
        "counters": payload.get("counters", {}),
        "user_id": member.id,
    })


# ---------------------------------------------------------------------------
# STEP 2C-B: visual ABAC admin UI
#
# Every ABAC mutation below is delegated to
# ``enterprise_control.abac_service`` (Step 2C-A) — the ONE canonical write
# path.  These views never touch ``ABACRule.objects`` directly.
#
# The browser speaks a *visual* vocabulary (object / attribute / operator /
# value) and never the stored condition JSON:
#   * incoming  : ``enterprise_control.abac_ui.deserialize_conditions`` turns the
#                 visual descriptors into canonical conditions and rejects
#                 anything outside the shipped catalogue;
#   * outgoing  : ``enterprise_control.abac_ui.serialize_rule`` turns stored
#                 rules into friendly labels.
#
# Security (see Step 2C-B spec §37):
#   * ``@login_required`` on every endpoint;
#   * ``@require_POST`` on every mutation (CSRF is enforced by middleware);
#   * the exact actor/ownership gate of ``_rbac_target`` — a user id from the
#     browser is never trusted;
#   * seller scope is *derived* from the target member, never read from the
#     request body;
#   * the target PermissionNode is re-resolved by the service against live,
#     active nodes;
#   * conditions are re-validated by ``abac_service.validate_conditions``.
# ---------------------------------------------------------------------------
def _abac_payload_for(member, rbac_payload=None) -> dict:
    """
    Visual ABAC payload for the Access tab.

    Reuses the already-built RBAC payload for the permission-key list so the page
    costs one matrix build plus a constant number of ABAC queries.
    """
    from enterprise_control.abac_ui import build_abac_ui_payload
    from enterprise_control.rbac_ui import list_role_templates

    seller = getattr(member, "seller", None)
    source = rbac_payload if isinstance(rbac_payload, dict) else _rbac_payload(member)
    keys = []
    for row in source.get("rows", []) or []:
        key = row.get("key")
        if key and key not in keys:
            keys.append(key)
    return build_abac_ui_payload(
        member, seller=seller, permission_keys=keys, role_options=list_role_templates()
    )


def _abac_payload(member) -> dict:
    from enterprise_control.abac_ui import build_abac_ui_payload
    from enterprise_control.rbac_ui import list_role_templates

    seller = getattr(member, "seller", None)
    keys = []
    try:
        for row in _rbac_payload(member).get("rows", []):
            key = row.get("key")
            if key and key not in keys:
                keys.append(key)
    except Exception:
        keys = []
    return build_abac_ui_payload(
        member, seller=seller, permission_keys=keys, role_options=list_role_templates()
    )


def _abac_error(exc: Exception, *, code: str, status: int, message: str = "") -> JsonResponse:
    detail = message or str(exc)
    return JsonResponse(
        {"success": False, "message": detail, "changed": 0, "errors": [code, detail]},
        status=status,
    )


def _abac_user_org_ids(member) -> dict:
    """
    Resolve the organisational ids the visual layer may substitute for
    "current user" / "my branch" sentinels.

    ``accounts.User`` does not carry ``branch_id`` / ``department_id`` today, so
    the company (seller) id is used as the branch fallback — exactly the
    fallback :func:`abac_service._check_branch_match` applies on the evaluator
    side.  Nothing is invented: if neither exists, the sentinel is rejected with
    a clear message instead of silently becoming a wrong id.
    """
    seller = getattr(member, "seller", None)
    branch_id = getattr(member, "branch_id", None)
    if branch_id is None:
        branch_id = getattr(member, "seller_id", None)
    department_id = getattr(member, "department_id", None)
    return {
        "current_user": member,
        "user_branch_id": branch_id,
        "user_department_id": department_id,
        "user_seller_id": getattr(member, "seller_id", None),
    }


def _abac_target_from_body(data: dict, member):
    """
    Translate the visual "applies to" control into service arguments.

    The three visible options map 1:1 onto the three targeting modes the
    Step 2C-A precedence contract understands:

        This user only            -> ``user=member``
        Anyone holding a role     -> ``role_template=<key>``
        Everyone in this company  -> neither (untargeted, seller-scoped)
    """
    raw = data.get("target")
    scope = ""
    role_key = ""
    if isinstance(raw, dict):
        scope = (raw.get("scope") or "").strip().lower()
        role_key = (raw.get("role_key") or "").strip().lower()
    else:
        scope = (data.get("scope") or "").strip().lower()
        role_key = (data.get("role_key") or "").strip().lower()

    if scope == "user":
        return {"user": member, "role_template": None}
    if scope == "role":
        if not role_key:
            raise ValueError("Choose the role this rule applies to.")
        return {"user": None, "role_template": role_key}
    if scope in ("", "company"):
        return {"user": None, "role_template": None}
    raise ValueError("Unknown 'applies to' selection.")


def _abac_priority_from_body(data: dict, default: int = 100) -> int:
    raw = data.get("priority", default)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ValueError("Priority must be a whole number.")
    if value < 0 or value > 100000:
        raise ValueError("Priority must be between 0 and 100000.")
    return value


def _abac_logic_from_body(data: dict, default: str = "all") -> str:
    logic = (data.get("logic") or default or "all").strip().lower()
    if logic not in ("all", "any"):
        raise ValueError("Rule logic must be 'all' or 'any'.")
    return logic


def _abac_effect_from_body(data: dict, default: str = "allow") -> str:
    effect = (data.get("effect") or default or "allow").strip().lower()
    if effect not in ("allow", "deny"):
        raise ValueError("Rule effect must be 'allow' or 'deny'.")
    return effect


@login_required
def abac_payload(request, user_id: int):
    """
    GET  /billing/users/<id>/abac/

    The single batched ABAC read: every applicable rule for every permission in
    the matrix (active *and* disabled), the visual catalogue, the counters and
    the Test Access context definition.  One request — never one per row.
    """
    actor, member, err = _rbac_target(request, user_id)
    if err is not None:
        return err
    payload = _abac_payload(member)
    return JsonResponse({
        "success": True,
        "message": "",
        "errors": [],
        "abac": payload,
        "counters": payload.get("counters", {}),
        "user_id": member.id,
    })


@login_required
@require_POST
def abac_rule_create(request, user_id: int):
    """
    POST /billing/users/<id>/abac/rule/create/

    Body (all visual, no JSON conditions):
        ``{"permission": "orders_edit", "effect": "allow"|"deny",
           "logic": "all"|"any", "priority": 100,
           "target": {"scope": "user"|"role"|"company", "role_key": "..."},
           "conditions": [ <visual descriptors> ]}``

    The permission key is re-resolved by ``abac_service`` against a live, active
    ``PermissionNode``; the seller scope is derived from the target member and
    never accepted from the browser.
    """
    actor, member, err = _rbac_target(request, user_id)
    if err is not None:
        return err

    from enterprise_control.abac_service import ConditionValidationError, create_abac_rule
    from enterprise_control.abac_ui import deserialize_conditions

    data = _rbac_json_body(request)
    permission = (data.get("permission") or data.get("key") or "").strip()

    try:
        effect = _abac_effect_from_body(data)
        logic = _abac_logic_from_body(data)
        priority = _abac_priority_from_body(data)
        targeting = _abac_target_from_body(data, member)
        conditions = deserialize_conditions(data.get("conditions"), **_abac_user_org_ids(member))
    except ConditionValidationError as exc:
        return _abac_error(exc, code="invalid_condition", status=400)
    except ValueError as exc:
        return _abac_error(exc, code="invalid_request", status=400)

    try:
        result = create_abac_rule(
            permission,
            actor,
            effect=effect,
            conditions=conditions,
            logic=logic,
            priority=priority,
            seller=getattr(member, "seller", None),
            is_active=bool(data.get("is_active", True)),
            **targeting,
        )
    except PermissionDenied:
        return JsonResponse(
            {"success": False, "message": "You are not allowed to create this condition.",
             "changed": 0, "errors": ["forbidden"]},
            status=403,
        )
    except ValueError as exc:
        return _abac_error(exc, code="invalid_request", status=400)
    except Exception:
        logger.exception("ABAC rule create failed", extra={"user_id": member.id})
        return _abac_error(RuntimeError("The condition could not be saved."),
                           code="server_error", status=500)

    payload = _abac_payload(member)
    return JsonResponse({
        "success": True,
        "message": f"{result.permission}: condition saved.",
        "changed": 1,
        "errors": [],
        "rule_id": result.rule_id,
        "abac": payload,
        "counters": payload.get("counters", {}),
        "user_id": member.id,
    })


@login_required
@require_POST
def abac_rule_update(request, user_id: int):
    """
    POST /billing/users/<id>/abac/rule/update/
    Body: ``{"rule_id": 12, "effect"?, "logic"?, "priority"?, "is_active"?,
              "conditions"?}``

    Used by Edit Rules, Save Rule, Enable and Disable.  Only the supplied
    fields change, and only the supplied actor may change them.
    """
    actor, member, err = _rbac_target(request, user_id)
    if err is not None:
        return err

    from enterprise_control.abac_service import ConditionValidationError, update_abac_rule
    from enterprise_control.abac_ui import deserialize_conditions

    data = _rbac_json_body(request)
    try:
        rule_id = int(data.get("rule_id"))
    except (TypeError, ValueError):
        return _abac_error(ValueError("A rule id is required."), code="invalid_request", status=400)

    kwargs = {}
    try:
        if data.get("effect") is not None:
            kwargs["effect"] = _abac_effect_from_body(data)
        if data.get("logic") is not None:
            kwargs["logic"] = _abac_logic_from_body(data, default="all")
        if data.get("priority") is not None:
            kwargs["priority"] = _abac_priority_from_body(data, default=100)
        if "conditions" in data:
            kwargs["conditions"] = deserialize_conditions(
                data.get("conditions"), **_abac_user_org_ids(member)
            )
    except ConditionValidationError as exc:
        return _abac_error(exc, code="invalid_condition", status=400)
    except ValueError as exc:
        return _abac_error(exc, code="invalid_request", status=400)

    if "is_active" in data:
        raw_active = data.get("is_active")
        if isinstance(raw_active, str):
            kwargs["is_active"] = raw_active.strip().lower() in ("1", "true", "on", "yes")
        else:
            kwargs["is_active"] = bool(raw_active)

    if not kwargs:
        return _abac_error(ValueError("Nothing to update."), code="invalid_request", status=400)

    try:
        result = update_abac_rule(rule_id, actor, **kwargs)
    except PermissionDenied:
        return JsonResponse(
            {"success": False, "message": "You are not allowed to change this condition.",
             "changed": 0, "errors": ["forbidden"]},
            status=403,
        )
    except ValueError as exc:
        return _abac_error(exc, code="invalid_request", status=400)
    except Exception:
        logger.exception("ABAC rule update failed", extra={"user_id": member.id, "rule_id": rule_id})
        return _abac_error(RuntimeError("The condition could not be saved."),
                           code="server_error", status=500)

    payload = _abac_payload(member)
    verb = "enabled" if kwargs.get("is_active") is True else (
        "disabled" if kwargs.get("is_active") is False else "updated"
    )
    return JsonResponse({
        "success": True,
        "message": f"Rule #{rule_id} {verb}.",
        "changed": 1 if result.changed else 0,
        "errors": [],
        "rule_id": rule_id,
        "abac": payload,
        "counters": payload.get("counters", {}),
        "user_id": member.id,
    })


@login_required
@require_POST
def abac_rule_delete(request, user_id: int):
    """
    POST /billing/users/<id>/abac/rule/delete/
    Body: ``{"rule_id": 12}``
    """
    actor, member, err = _rbac_target(request, user_id)
    if err is not None:
        return err

    from enterprise_control.abac_service import delete_abac_rule

    data = _rbac_json_body(request)
    try:
        rule_id = int(data.get("rule_id"))
    except (TypeError, ValueError):
        return _abac_error(ValueError("A rule id is required."), code="invalid_request", status=400)

    try:
        result = delete_abac_rule(rule_id, actor)
    except PermissionDenied:
        return JsonResponse(
            {"success": False, "message": "You are not allowed to delete this condition.",
             "changed": 0, "errors": ["forbidden"]},
            status=403,
        )
    except ValueError as exc:
        return _abac_error(exc, code="not_found", status=404)
    except Exception:
        logger.exception("ABAC rule delete failed", extra={"user_id": member.id, "rule_id": rule_id})
        return _abac_error(RuntimeError("The condition could not be deleted."),
                           code="server_error", status=500)

    payload = _abac_payload(member)
    return JsonResponse({
        "success": True,
        "message": f"Rule #{rule_id} deleted." if result.deleted else "Nothing to delete.",
        "changed": 1 if result.deleted else 0,
        "errors": [],
        "rule_id": rule_id,
        "abac": payload,
        "counters": payload.get("counters", {}),
        "user_id": member.id,
    })


@login_required
@require_POST
def abac_rule_duplicate(request, user_id: int):
    """
    POST /billing/users/<id>/abac/rule/duplicate/
    Body: ``{"rule_id": 12}``

    Returns an **unsaved draft** of the rule so it can be loaded into the visual
    builder.  Nothing is written to the database: a duplicate can never be
    created silently, the admin must still press "Save Rule".
    """
    actor, member, err = _rbac_target(request, user_id)
    if err is not None:
        return err

    from enterprise_control.models import ABACRule
    from enterprise_control.rbac_service import _can_actor_manage
    from enterprise_control.abac_ui import duplicate_rule_draft

    data = _rbac_json_body(request)
    try:
        rule_id = int(data.get("rule_id"))
    except (TypeError, ValueError):
        return _abac_error(ValueError("A rule id is required."), code="invalid_request", status=400)

    rule = ABACRule.objects.select_related(
        "permission_node", "user", "role_template", "seller"
    ).filter(pk=rule_id).first()
    if rule is None:
        return _abac_error(ValueError(f"ABACRule not found: {rule_id}."), code="not_found", status=404)

    # Same authorisation contract as delete/update — an actor may not read a
    # rule they could not have changed.
    if not _can_actor_manage(actor, rule.user):
        return JsonResponse(
            {"success": False, "message": "You are not allowed to copy this condition.",
             "changed": 0, "errors": ["forbidden"]},
            status=403,
        )

    seller = getattr(member, "seller", None)
    seller_label = ""
    if seller is not None:
        seller_label = str(getattr(seller, "name", "") or f"Company #{seller.id}")
    return JsonResponse({
        "success": True,
        "message": "Draft copied. Review it and press “Save Rule” to store the duplicate.",
        "changed": 0,
        "errors": [],
        "rule_id": rule_id,
        "draft": duplicate_rule_draft(rule, seller_label=seller_label),
        "user_id": member.id,
    })


@login_required
@require_POST
def abac_test(request, user_id: int):
    """
    POST /billing/users/<id>/abac/test/
    Body: ``{"permission": "orders_edit", "context": {...}}``

    "Test Access" is a **what-if** simulation: the browser describes a record
    (branch, amount, status, owner) and the real Step 2C-A evaluator produces
    the three-stage answer.  There is no second evaluator anywhere — not in the
    browser and not in this view.
    """
    actor, member, err = _rbac_target(request, user_id)
    if err is not None:
        return err

    from enterprise_control.abac_ui import build_test_context, evaluate_access

    data = _rbac_json_body(request)
    permission = (data.get("permission") or data.get("key") or "").strip()
    if not permission:
        return _abac_error(ValueError("Choose a permission to test."), code="invalid_request", status=400)

    seller = getattr(member, "seller", None)
    context = data.get("context")
    if not isinstance(context, dict):
        context = {}

    resource, echo = build_test_context(context, user=member, seller=seller)
    try:
        result = evaluate_access(member, permission, resource=resource, seller=seller)
    except ValueError as exc:
        return _abac_error(exc, code="invalid_request", status=400)
    except Exception:
        logger.exception("ABAC test evaluation failed", extra={"user_id": member.id})
        return _abac_error(RuntimeError("The access test could not be evaluated."),
                           code="server_error", status=500)

    return JsonResponse({
        "success": True,
        "message": "",
        "errors": [],
        "changed": 0,
        "permission": permission,
        "context": echo,
        "result": result,
        "user_id": member.id,
    })


@login_required
def abac_explain(request, user_id: int):
    """
    GET  /billing/users/<id>/abac/explain/?permission=orders_edit[&ctx=<json>]

    The upgraded "Why?" chain.  ``ctx`` is an optional Test Access context so
    the answer can include per-condition pass/fail with real values; without it
    record-scoped conditions are honestly reported as "needs a record" instead of
    being guessed.
    """
    actor, member, err = _rbac_target(request, user_id)
    if err is not None:
        return err

    from enterprise_control.abac_ui import build_test_context, evaluate_access

    permission = (request.GET.get("permission") or "").strip()
    if not permission:
        return _abac_error(ValueError("A permission key is required."), code="invalid_request", status=400)

    context = {}
    raw_ctx = request.GET.get("ctx") or ""
    if raw_ctx:
        try:
            parsed = json.loads(raw_ctx)
            if isinstance(parsed, dict):
                context = parsed
        except Exception:
            context = {}

    seller = getattr(member, "seller", None)
    resource = None
    if context:
        resource, _echo = build_test_context(context, user=member, seller=seller)

    try:
        result = evaluate_access(member, permission, resource=resource, seller=seller)
    except ValueError as exc:
        return _abac_error(exc, code="invalid_request", status=400)
    except Exception:
        logger.exception("ABAC explain failed", extra={"user_id": member.id})
        return _abac_error(RuntimeError("The explanation could not be built."),
                           code="server_error", status=500)

    return JsonResponse({
        "success": True,
        "message": "",
        "errors": [],
        "changed": 0,
        "permission": permission,
        "has_context": bool(context),
        "result": result,
        "user_id": member.id,
    })


def _apgs_matrix_for(member) -> dict:
    """Step 2A: read-only APGS permission matrix for the billing user edit view.

    Returns an empty dict-shaped matrix if the matrix cannot be built (e.g. the
    enterprise APGS app is unavailable) so the Access tab still renders.
    Performs no DB writes.
    """
    try:
        seller = getattr(member, "seller", None)
        from saas.utils.registry import build_permission_matrix_for_user

        return build_permission_matrix_for_user(member, seller=seller)
    except Exception:
        return {"rows": [], "by_module": [], "counters": {
            "total": 0, "role_granted": 0,
            "explicit_allow": 0, "explicit_deny": 0, "effective": 0,
        }}


def _razorpay_create_order(gateway: PaymentGateway, invoice: BillingInvoice) -> tuple[bool, dict]:
    """
    Create Razorpay order using REST API. Returns (ok, payload).
    """
    try:
        key_id, key_secret = _razorpay_credentials(gateway)
    except ValueError as exc:
        return False, {"error": str(exc)}

    amount = invoice.amount
    try:
        amount_paise = int((Decimal(str(amount)) * Decimal("100")).quantize(Decimal("1")))
    except Exception:
        amount_paise = int(float(amount) * 100)

    data = {
        "amount": max(amount_paise, 100),  # minimum 1 INR
        "currency": "INR",
        "receipt": invoice.invoice_number,
        "notes": {"plan_id": str(invoice.plan_id), "invoice_id": str(invoice.id)},
    }
    try:
        resp = requests.post(
            "https://api.razorpay.com/v1/orders",
            auth=(key_id, key_secret),
            json=data,
            timeout=12,
        )
        if not resp.ok:
            return False, {"error": f"Razorpay order create failed ({resp.status_code}).", "details": resp.text}
        body = resp.json()
        order_id = body.get("id") or ""
        if not order_id:
            return False, {"error": "Razorpay did not return order id.", "details": body}
        return True, {"order_id": order_id, "amount": data["amount"], "currency": "INR"}
    except Exception as exc:
        return False, {"error": "Razorpay request failed.", "details": str(exc)}


def _razorpay_verify_signature(gateway: PaymentGateway, order_id: str, payment_id: str, signature: str) -> bool:
    try:
        _, key_secret = _razorpay_credentials(gateway)
    except ValueError:
        return False
    if not order_id or not payment_id or not signature:
        return False
    message = f"{order_id}|{payment_id}".encode("utf-8")
    expected = hmac.new(key_secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, (signature or "").strip())

# --------------------------------------------------------------------------------
# CUSTOM LOGIN HANDLER (Role-Based Redirect)
# --------------------------------------------------------------------------------
def login_user(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        user = authenticate(username=username, password=password)

        if user:
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            # ✅ Role-based redirect
            if user.is_superuser:
                return redirect("/admin/")  # Full admin
            elif user.is_staff:
                return redirect("billing:dashboard")  # Staff dashboard
            else:
                return redirect("billing:commerce_dashboard")  # Normal user dashboard
        else:
            messages.error(request, "Invalid credentials.")
            return redirect("login")

    return render(request, "billing/login.html")


# --------------------------------------------------------------------------------
# PLAN SELECTION
# --------------------------------------------------------------------------------
@login_required
def upgrade_plan(request):
    """
    Compatibility redirect: legacy /billing/upgrade/ -> centralized /billing/choose-plan/
    """
    return redirect("billing:choose_plan")


@login_required
def plan_management(request):
    """
    Compatibility redirect: legacy /billing/plan-management/ -> centralized /billing/choose-plan/
    """
    return redirect("billing:choose_plan")


@login_required
def choose_plan(request):
    """
    Authoritative Centralized Plan Selection and Subscription Management View.
    Handles:
    - Context-aware browsing (new subscription, upgrade, renewal, downgrade, admin context)
    - Server-side authoritative plan pricing and feature entitlements
    - Direct activation for free tier, checkout redirect for paid tiers
    """
    sync_feature_registry()
    plans = Plan.objects.filter(active=True).order_by("price_monthly", "price")
    subscription = get_active_subscription(request.user)
    current_plan = subscription.plan if subscription else get_effective_plan(request.user)

    # Entitlement feature matrix
    features = FeatureRegistry.objects.filter(active=True).order_by("group", "sort_order", "id")
    plan_features = {}
    for plan in plans:
        plan_features[plan.id] = set(
            PlanFeature.objects.filter(plan=plan, enabled=True).values_list("feature_id", flat=True)
        )

    # Context indicators from GET parameters
    action_context = request.GET.get("action", "select")
    reason = request.GET.get("reason", "")
    target_plan_id = request.GET.get("plan_id")

    if request.method == "POST":
        plan_id = request.POST.get("plan_id")
        if not plan_id:
            messages.error(request, "No plan selected.")
            return redirect("billing:choose_plan")

        plan = get_object_or_404(Plan, id=plan_id, active=True)

        # Free tier activation
        if plan.is_free or plan.price == 0 or (plan.price_monthly == 0 and plan.price_yearly == 0):
            # Server-side authoritative activation
            upgrade_subscription(request.user, plan)
            invoice, _ = BillingInvoice.objects.get_or_create(
                user=request.user,
                plan=plan,
                defaults={"amount": 0, "paid": True, "status": "paid"}
            )
            SubscriptionHistory.objects.create(
                user=request.user,
                plan=plan,
                event_type="plan_change",
                details={"source": "choose_plan", "free": True, "invoice_id": invoice.id},
            )
            messages.success(request, f"'{plan.name}' activated successfully.")
            return redirect("billing:dashboard")
        else:
            # Paid tier checkout
            invoice = BillingInvoice.objects.create(
                user=request.user,
                plan=plan,
                amount=plan.price_monthly or plan.price,
                status="unpaid",
            )
            SubscriptionHistory.objects.create(
                user=request.user,
                plan=plan,
                event_type="upgrade_initiated",
                details={"invoice_id": invoice.id, "source": "choose_plan"},
            )
            return redirect(f"/billing/checkout/?plan_id={plan.id}")

    context = {
        "plans": plans,
        "current_plan": current_plan,
        "subscription": subscription,
        "features": features,
        "plan_features": plan_features,
        "action_context": action_context,
        "reason": reason,
        "target_plan_id": target_plan_id,
    }
    return render(request, "billing/choose_plan.html", context)



# --------------------------------------------------------------------------------
# CHECKOUT PAGE
# --------------------------------------------------------------------------------
@login_required
def checkout(request):
    plan_id = request.GET.get("plan_id")
    plan = get_object_or_404(Plan, id=plan_id)

    invoice = BillingInvoice.objects.filter(
        user=request.user,
        plan=plan,
        status="unpaid",
    ).order_by("-created_at").first()
    if not invoice:
        invoice = BillingInvoice.objects.create(
            user=request.user,
            plan=plan,
            amount=plan.price_monthly or plan.price,
            status="unpaid",
        )

    razorpay_ctx = None

    # Optional auto-gateway for landing CTAs after public-checkout.
    auto = (request.GET.get("auto") or "").strip()
    if request.method == "GET" and auto:
        gateway = PaymentGateway.objects.filter(active=True).order_by("-provider", "id").first()
        if gateway and gateway.provider == "razorpay":
            ok, payload = _razorpay_create_order(gateway, invoice)
            if ok:
                invoice.payment_reference = payload["order_id"]
                invoice.save(update_fields=["payment_reference"])
                razorpay_ctx = {
                    # The public checkout key must come from the same validated
                    # env configuration used to create the order.
                    "key_id": _razorpay_credentials(gateway)[0],
                    "order_id": payload["order_id"],
                    "amount": payload["amount"],
                    "currency": payload["currency"],
                }
            else:
                messages.error(request, payload.get("error") or "Razorpay is not available.")

    if request.method == "POST":
        gateway_id = request.POST.get("gateway_id")
        gateway = PaymentGateway.objects.filter(id=gateway_id, active=True).first()
        if not gateway:
            messages.error(request, "Please select an active payment gateway.")
            return redirect(f"/billing/checkout/?plan_id={plan.id}")

        # Dummy flow (strictly restricted to PAYMENT_DEMO_MODE)
        if gateway.provider == "dummy":
            if not getattr(settings, "PAYMENT_DEMO_MODE", False):
                messages.error(request, "Demo payment mode is disabled in this environment.")
                return redirect(f"/billing/checkout/?plan_id={plan.id}")
            invoice.paid = True
            invoice.status = "paid"
            invoice.payment_reference = "dummy"
            invoice.save(update_fields=["paid", "status", "payment_reference"])
            upgrade_subscription(request.user, plan)
            return redirect(f"{reverse('billing:payment-success', kwargs={'plan_id': plan.id})}?invoice_id={invoice.id}")

        if gateway.provider == "razorpay":
            ok, payload = _razorpay_create_order(gateway, invoice)
            if not ok:
                messages.error(request, payload.get("error") or "Razorpay is not available.")
                return redirect(f"/billing/checkout/?plan_id={plan.id}")
            invoice.payment_reference = payload["order_id"]
            invoice.save(update_fields=["payment_reference"])
            razorpay_ctx = {
                # The public checkout key must come from the same validated
                # env configuration used to create the order.
                "key_id": _razorpay_credentials(gateway)[0],
                "order_id": payload["order_id"],
                "amount": payload["amount"],
                "currency": payload["currency"],
            }
            gateways = PaymentGateway.objects.filter(active=True)
            return render(
                request,
                "billing/checkout.html",
                {"plan": plan, "invoice": invoice, "gateways": gateways, "razorpay": razorpay_ctx, "selected_gateway_id": gateway.id},
            )

        # Real gateway placeholder
        messages.info(request, f"Proceed to {gateway.name} payment. (Integration pending)")
        return redirect("billing:checkout")  # stay on page

    gateways = PaymentGateway.objects.filter(active=True)
    return render(request, "billing/checkout.html", {
        "plan": plan,
        "invoice": invoice,
        "gateways": gateways,
        "razorpay": razorpay_ctx,
    })


def public_checkout(request):
    """
    Public checkout used from landing page Pay Now.

    Creates a lightweight user (OTP bypass) and logs them in so the normal
    billing checkout can proceed even when DESKTOP_MODE is off.
    """
    plan_id = request.GET.get("plan_id") or request.POST.get("plan_id")
    plan = get_object_or_404(Plan, id=plan_id)

    if request.user.is_authenticated:
        return redirect(f"/billing/checkout/?plan_id={plan.id}&auto=1")

    if request.method == "POST":
        name = (request.POST.get("name") or "").strip()
        email = (request.POST.get("email") or "").strip().lower()
        mobile = (request.POST.get("mobile") or "").strip()

        if not email or "@" not in email:
            messages.error(request, "Please enter a valid email.")
            return redirect(f"/billing/public-checkout/?plan_id={plan.id}")
        if not mobile or len("".join([c for c in mobile if c.isdigit()])) < 10:
            messages.error(request, "Please enter a valid mobile number.")
            return redirect(f"/billing/public-checkout/?plan_id={plan.id}")

        # If user already exists, ask them to login (avoid hijacking).
        existing = User.objects.filter(email=email).first() or User.objects.filter(mobile=mobile).first()
        if existing:
            next_url = f"/billing/checkout/?plan_id={plan.id}&auto=1"
            return redirect(f"/accounts/login/?next={next_url}")

        password = get_random_string(16)
        user = User(email=email, username=(name or email.split("@")[0]), mobile=mobile)
        user.set_password(password)
        user.is_active = True
        # mark verified to avoid OTP flow for landing payments
        for attr in ("is_otp_verified", "email_verified", "mobile_verified"):
            if hasattr(user, attr):
                setattr(user, attr, True)
        user.save()

        try:
            KhataProfile.objects.get_or_create(
                user=user,
                defaults={
                    "created_from": "signup",
                    "mobile": mobile,
                    "full_name": name or (user.username or ""),
                },
            )
        except Exception:
            pass

        user.backend = "django.contrib.auth.backends.ModelBackend"
        login(request, user)
        return redirect(f"/billing/checkout/?plan_id={plan.id}&auto=1")

    return render(request, "billing/public_checkout.html", {"plan": plan, "hide_sidebar": True})


def _razorpay_fetch_payment(gateway: PaymentGateway, payment_id: str):
    """Fetch trusted Razorpay payment details via REST API. Returns dict or None."""
    if not isinstance(payment_id, str) or not re.fullmatch(r"pay_[A-Za-z0-9]{1,64}", payment_id):
        return None
    try:
        key_id, key_secret = _razorpay_credentials(gateway)
        resp = requests.get(
            f"https://api.razorpay.com/v1/payments/{payment_id}",
            auth=(key_id, key_secret),
            timeout=12,
            allow_redirects=False,
            verify=True,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _razorpay_expected_paise(invoice):
    """Return exact integer paise for a positive <=2-decimal BillingInvoice amount, or None."""
    from decimal import Decimal, InvalidOperation

    try:
        inv_amount = Decimal(str(getattr(invoice, "amount", "0") or "0"))
    except (InvalidOperation, TypeError, ValueError):
        return None
    if inv_amount <= 0 or inv_amount != inv_amount.quantize(Decimal("0.01")):
        return None
    return int(inv_amount * 100)


@csrf_exempt
@login_required
@require_POST
def razorpay_verify(request):
    """
    Verify Razorpay payment signature sent from checkout.js handler.
    """
    try:
        payload = json.loads((request.body or b"{}").decode("utf-8", errors="ignore") or "{}")
    except Exception:
        payload = {}

    order_id = (payload.get("razorpay_order_id") or "").strip()
    payment_id = (payload.get("razorpay_payment_id") or "").strip()
    signature = (payload.get("razorpay_signature") or "").strip()
    plan_id = payload.get("plan_id")

    if not (order_id.startswith("order_") and payment_id.startswith("pay_") and signature and plan_id):
        return JsonResponse({"ok": False, "message": "Missing payment fields."}, status=400)

    gateway = PaymentGateway.objects.filter(provider="razorpay", active=True).first()
    if not gateway:
        return JsonResponse({"ok": False, "message": "Razorpay gateway not configured."}, status=400)

    if not _razorpay_verify_signature(gateway, order_id, payment_id, signature):
        return JsonResponse({"ok": False, "message": "Payment verification failed."}, status=400)

    invoice_matches = list(
        BillingInvoice.objects.filter(user=request.user, plan_id=plan_id, payment_reference=order_id)[:2]
    )
    if len(invoice_matches) != 1:
        return JsonResponse({"ok": False, "message": "Invoice not found."}, status=404)
    invoice = invoice_matches[0]
    expected_paise = _razorpay_expected_paise(invoice)
    if expected_paise is None:
        return JsonResponse({"ok": False, "message": "Invalid invoice amount."}, status=400)

    fetched_payment = _razorpay_fetch_payment(gateway, payment_id)
    if not fetched_payment:
        return JsonResponse({"ok": False, "message": "Payment verification failed."}, status=400)
    raw_amount = fetched_payment.get("amount")
    if isinstance(raw_amount, bool) or not isinstance(raw_amount, int):
        return JsonResponse({"ok": False, "message": "Payment verification failed."}, status=400)
    fetched_paise = raw_amount
    if (
        (fetched_payment.get("id") or "").strip() != payment_id
        or (fetched_payment.get("order_id") or "").strip() != order_id
        or fetched_paise != expected_paise
        or str(fetched_payment.get("currency") or "").strip().upper() != "INR"
        or str(fetched_payment.get("status") or "").strip().lower() != "captured"
    ):
        return JsonResponse({"ok": False, "message": "Payment verification failed."}, status=400)

    with transaction.atomic():
        updated = BillingInvoice.objects.filter(id=invoice.id, paid=False).update(
            paid=True,
            status="paid",
        )
        if updated == 0:
            return JsonResponse({"ok": True, "redirect_url": f"{reverse('billing:payment-success', kwargs={'plan_id': int(plan_id)})}?invoice_id={invoice.id}"})

        plan = Plan.objects.get(id=plan_id)
        upgrade_subscription(request.user, plan)

    return JsonResponse({"ok": True, "redirect_url": f"{reverse('billing:payment-success', kwargs={'plan_id': int(plan_id)})}?invoice_id={invoice.id}"})


# --------------------------------------------------------------------------------
# PAYMENT SUCCESS PAGE
# --------------------------------------------------------------------------------
@login_required
def payment_success(request, plan_id):
    plan = Plan.objects.filter(id=plan_id).first()
    if plan is None:
        return render(
            request,
            "billing/payment_success.html",
            {
                "plan": None,
                "invoice": None,
                "subscription": None,
                "payment_state": "INVALID",
                "billing_url": reverse("billing:dashboard"),
            },
        )

    raw_invoice_id = (request.GET.get("invoice_id") or "").strip()
    if not raw_invoice_id or not raw_invoice_id.isdigit():
        return render(
            request,
            "billing/payment_success.html",
            {
                "plan": None,
                "invoice": None,
                "subscription": None,
                "payment_state": "INVALID",
                "billing_url": reverse("billing:dashboard"),
            },
        )

    latest_invoice = BillingInvoice.objects.filter(
        id=int(raw_invoice_id), user=request.user, plan=plan
    ).first()
    if latest_invoice is None:
        return render(
            request,
            "billing/payment_success.html",
            {
                "plan": None,
                "invoice": None,
                "subscription": None,
                "payment_state": "INVALID",
                "billing_url": reverse("billing:dashboard"),
            },
        )
    active_sub = Subscription.objects.filter(user=request.user, plan=plan, status="active").order_by("-created_at").first()

    payment_state = "PENDING"
    if latest_invoice is not None:
        inv_status = str(getattr(latest_invoice, "status", "") or "").strip().lower()
        if getattr(latest_invoice, "paid", False) or inv_status in {"paid", "success", "succeeded", "completed"}:
            payment_state = "SUCCESS"
        elif inv_status in {"failed", "error"}:
            payment_state = "FAILED"
        elif inv_status in {"cancelled", "canceled"}:
            payment_state = "CANCELLED"
        else:
            payment_state = "PENDING"

    return render(
        request,
        "billing/payment_success.html",
        {
            "plan": plan,
            "invoice": latest_invoice,
            "subscription": active_sub,
            "payment_state": payment_state,
            "billing_url": reverse("billing:dashboard"),
        },
    )


# --------------------------------------------------------------------------------
# BILLING DASHBOARD (Plan + User Management)
# --------------------------------------------------------------------------------
@login_required
def dashboard(request):
    """
    Billing dashboard.

    - Shows plan/subscription/invoices for everyone.
    - Shows "Manage Users" for billing managers (Admin/Staff/has permission).
    """
    user = request.user
    can_manage_users = _can_manage_linked_users(user)
    linked_users = _linked_users_qs(user)[:12] if can_manage_users else User.objects.none()
    linked_users_count = _linked_users_qs(user).count() if can_manage_users else 0
    linked_by_role = []
    if can_manage_users:
        try:
            linked_by_role = list(
                _linked_users_qs(user)
                .values("billing_role_type")
                .order_by("billing_role_type")
                .annotate(total=Count("id"))
            )
        except Exception:
            linked_by_role = []

    plans = Plan.objects.filter(active=True).order_by("price")
    invoices = request.user.billing_invoices.all().order_by("-created_at")[:10]
    subscriptions = request.user.billing_subscriptions.all().order_by("-created_at")[:5]

    plan = None
    can_add_commerce = False
    try:
        plan = get_effective_plan(user)
        can_add_commerce = bool(getattr(getattr(plan, "feature_toggle", None), "allow_commerce", False))
    except Exception:
        plan = None

    try:
        from billing.hierarchy import billing_hierarchy_config

        hierarchy_cfg = billing_hierarchy_config()
    except Exception:
        hierarchy_cfg = {}

    return render(request, "billing/dashboard.html", {
        "plans": plans,
        "invoices": invoices,
        "subscriptions": subscriptions,
        "can_manage_users": can_manage_users,
        "linked_users": linked_users,
        "linked_users_count": linked_users_count,
        "linked_by_role": linked_by_role,
        "can_add_commerce": can_add_commerce,
        "effective_plan": plan,
        "hierarchy_cfg": hierarchy_cfg,
    })


# --------------------------------------------------------------------------------
# LINKED USERS (Billing Profile -> Manage All Users)
# --------------------------------------------------------------------------------
@login_required
def users_manage(request):
    user = request.user
    if not _can_manage_linked_users(user):
        return HttpResponse("Forbidden", status=403)

    qs = _linked_users_qs(user)
    role_type = (request.GET.get("role_type") or "").strip()
    status_filter = (request.GET.get("status") or "").strip().lower()
    q = (request.GET.get("q") or "").strip()

    if role_type:
        qs = qs.filter(billing_role_type=role_type)
    if status_filter == "active":
        qs = qs.filter(is_active=True)
    elif status_filter == "inactive":
        qs = qs.filter(is_active=False)
    if q:
        qs = qs.filter(Q(email__icontains=q) | Q(username__icontains=q) | Q(mobile__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q))

    counts = qs.values("billing_role_type").order_by("billing_role_type").annotate(total=Count("id"))
    
    total_users_count = qs.count()
    active_users_count = qs.filter(is_active=True).count()
    inactive_users_count = qs.filter(is_active=False).count()

    paginator = Paginator(qs, 20)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(
        request,
        "billing/users_list.html",
        {
            "page_obj": page_obj,
            "linked_users": page_obj.object_list,
            "counts": list(counts),
            "role_type": role_type,
            "status": status_filter,
            "q": q,
            "total_users_count": total_users_count,
            "active_users_count": active_users_count,
            "inactive_users_count": inactive_users_count,
        },
    )


@login_required
def users_create(request):
    owner = request.user
    if not _can_manage_linked_users(owner):
        return HttpResponse("Forbidden", status=403)

    if request.method == "POST":
        form = LinkedBillingUserForm(request.POST, owner=owner)
        if form.is_valid():
            member = form.save()
            messages.success(request, f"User created: {member.email}")
            return redirect("billing:users_manage")
        messages.error(request, "Please fix the errors below.")
    else:
        form = LinkedBillingUserForm(owner=owner)

    return render(request, "billing/user_form.html", {"form": form, "mode": "create"})


@login_required
def users_edit(request, user_id: int):
    owner = request.user
    if not _can_manage_linked_users(owner):
        return HttpResponse("Forbidden", status=403)

    if getattr(owner, "is_superuser", False) or getattr(owner, "is_staff", False):
        member = get_object_or_404(User, id=int(user_id))
    else:
        member = get_object_or_404(User, id=int(user_id), parent=owner)

    # Preload feature overrides for display (safe, best-effort)
    try:
        ensure_user_feature_overrides(member, sync_plan=True)
    except Exception:
        pass

    # Allow-list permissions toggles (stored in member.permissions_json)
    permission_toggles = [
        ("portal.view_invoices", "View Invoices"),
        ("portal.view_reports", "View Reports"),
        ("portal.place_orders", "Place Orders"),
        ("portal.make_payments", "Make Payments"),
        ("billing.user.view_reports", "Billing Reports (Org)"),
        ("billing.user.manage_billing", "Manage Billing"),
        ("billing.user.manage_subusers", "Manage Sub Users"),
        ("billing.user.manage_locations", "Manage Locations"),
        ("billing.user.manage_api_keys", "Manage API Keys"),
    ]

    def _get_perm_state(u, key: str) -> bool:
        try:
            return bool(u.has_permission(key))
        except Exception:
            blob = getattr(u, "permissions_json", None) or {}
            return bool(isinstance(blob, dict) and blob.get(key) in {True, 1, "1", "true", "yes", "on"})

    feature_groups = ["Portal", "Billing", "Commerce", "Inventory", "Advanced"]
    features = list(
        FeatureRegistry.objects.filter(active=True, group__in=feature_groups).order_by("group", "sort_order", "id")[:80]
    )
    overrides = {
        o.feature_id: o
        for o in UserFeatureOverride.objects.filter(user=member, feature__in=features).select_related("feature")
    }
    try:
        from billing.services import user_has_feature
    except Exception:
        user_has_feature = None

    feature_rows = []
    for f in features:
        ov = overrides.get(f.id)
        effective = False
        try:
            effective = bool(user_has_feature(member, f.key)) if user_has_feature else bool(ov.is_enabled if ov else False)
        except Exception:
            effective = bool(ov.is_enabled) if ov else False
        feature_rows.append(
            {
                "id": f.id,
                "group": f.group,
                "label": f.label,
                "key": f.key,
                "effective": effective,
                "overridden": bool(ov and (ov.note or "").strip().lower() == "manual"),
            }
        )
    feature_key_to_id = {row["key"]: int(row["id"]) for row in feature_rows if row.get("key") and row.get("id")}

    # Quick presets: simplified role + permission setup
    quick_presets = [
        {
            "id": "customer_basic",
            "label": "Customer (Basic)",
            "desc": "Customer portal + view invoices + place orders",
            "perm_on": ["portal.view_invoices", "portal.place_orders"],
            "perm_off": ["portal.make_payments", "portal.view_reports"],
            "feature_on": ["portal.customer"],
            "feature_off": ["portal.supplier"],
        },
        {
            "id": "customer_full",
            "label": "Customer (Full)",
            "desc": "Customer portal + invoices + orders + payments + reports",
            "perm_on": ["portal.view_invoices", "portal.place_orders", "portal.make_payments", "portal.view_reports"],
            "perm_off": [],
            "feature_on": ["portal.customer", "portal.payments"],
            "feature_off": ["portal.supplier"],
        },
        {
            "id": "supplier_basic",
            "label": "Supplier (Basic)",
            "desc": "Supplier portal + purchases + billing view",
            "perm_on": ["portal.view_invoices"],
            "perm_off": ["portal.place_orders"],
            "feature_on": ["portal.supplier", "commerce.purchase"],
            "feature_off": ["portal.customer"],
        },
        {
            "id": "vendor_basic",
            "label": "Vendor (Basic)",
            "desc": "Commerce orders + inventory",
            "perm_on": [],
            "perm_off": [],
            "feature_on": ["commerce.orders", "commerce.inventory"],
            "feature_off": [],
        },
        {
            "id": "field_agent_basic",
            "label": "Field Agent (Basic)",
            "desc": "Field agent module access",
            "perm_on": [],
            "perm_off": [],
            "feature_on": ["field.agents"],
            "feature_off": [],
        },
        {
            "id": "sub_user_viewer",
            "label": "Sub User (Viewer)",
            "desc": "Read-only basic access (no portal actions)",
            "perm_on": [],
            "perm_off": ["portal.place_orders", "portal.make_payments"],
            "feature_on": [],
            "feature_off": ["portal.customer", "portal.supplier"],
        },
    ]

    action = (request.POST.get("action") or "").strip().lower() if request.method == "POST" else ""
    if request.method == "POST" and action in {"toggle_active", "reset_password", "send_welcome_kit", "impersonate", "assign_company_branch", "branch_assign", "branch_revoke"}:
        if action == "assign_company_branch":
            from core_settings.branch_rbac import ROLE_DEFAULTS
            from core_settings.company_views import Branch, Company, TenantMembership
            from core_settings.models import BranchRoleAssignment
            comp_id = (request.POST.get("company_id") or "").strip()
            branch_id = (request.POST.get("branch_id") or "").strip()
            b_role = (request.POST.get("branch_role") or "staff").strip().lower()
            if b_role not in ROLE_DEFAULTS:
                b_role = "staff"
            comp = Company.objects.filter(id=comp_id).first() if comp_id else None
            if comp:
                TenantMembership.objects.update_or_create(
                    user=member, company=comp, defaults={"tenant": comp.tenant, "is_active": True}
                )
                if branch_id:
                    branch = Branch.objects.filter(id=branch_id, company=comp).first()
                    if branch:
                        BranchRoleAssignment.objects.update_or_create(
                            user=member, branch_id=str(branch.id), defaults={"role": b_role}
                        )
            messages.success(request, "Optional company/branch assignment updated.")
            return redirect("billing:users_edit", user_id=member.id)
        if action == "branch_assign":
            from apps.platform.identity.models import Branch
            from core_settings.models import BranchRoleAssignment
            b_id = (request.POST.get("branch_id") or "").strip()
            b_role = (request.POST.get("branch_role") or "staff").strip().lower()
            if b_role not in {"owner", "manager", "accountant", "sales", "inventory", "staff"}:
                messages.error(request, "Invalid branch role.")
                return redirect("billing:users_edit", user_id=member.id)
            if getattr(owner, "is_superuser", False):
                branch = Branch.objects.filter(id=b_id, is_active=True).first()
            else:
                owner_comp = getattr(getattr(owner, "userprofile", None), "company", None)
                branch = Branch.objects.filter(id=b_id, company=owner_comp, is_active=True).first() if owner_comp else None
            if not branch:
                messages.error(request, "Branch not found or not authorized.")
                return redirect("billing:users_edit", user_id=member.id)
            with transaction.atomic():
                BranchRoleAssignment.objects.update_or_create(
                    user=member, branch_id=str(branch.id), defaults={"role": b_role}
                )
            messages.success(request, f"Branch {branch.name} assigned with role {b_role}.")
            return redirect("billing:users_edit", user_id=member.id)

        if action == "branch_revoke":
            from core_settings.models import BranchRoleAssignment
            b_id = (request.POST.get("branch_id") or "").strip()
            with transaction.atomic():
                BranchRoleAssignment.objects.filter(user=member, branch_id=str(b_id)).delete()
            messages.success(request, "Branch assignment revoked.")
            return redirect("billing:users_edit", user_id=member.id)

        if action == "toggle_active":
            member.is_active = not bool(member.is_active)
            member.save(update_fields=["is_active"])
            messages.success(request, f"Login {'enabled' if member.is_active else 'disabled'} for {member.email}.")
            return redirect("billing:users_edit", user_id=member.id)

        if action == "impersonate":
            # Secure view-as-user: only allow for linked users under the current owner.
            # Store return info in session so we can restore later.
            request.session["impersonator_id"] = owner.id
            request.session["impersonator_return"] = reverse("billing:users_edit", kwargs={"user_id": member.id})
            try:
                from django.contrib.auth import login as auth_login
                from django.conf import settings

                backend = "django.contrib.auth.backends.ModelBackend"
                try:
                    backend = (getattr(settings, "AUTHENTICATION_BACKENDS", None) or [backend])[0]
                except Exception:
                    pass
                auth_login(request, member, backend=backend)
            except Exception:
                return HttpResponse("Unable to impersonate", status=500)

            messages.info(request, f"Viewing as {member.email}. Use 'Return to Admin' to switch back.")
            return redirect("accounts:role_dashboard")

        if action in {"reset_password", "send_welcome_kit"}:
            new_password = secrets.token_urlsafe(10).replace("-", "").replace("_", "")[:12]
            member.set_password(new_password)
            member.is_otp_verified = False
            member.save(update_fields=["password", "is_otp_verified"])

            login_url = _build_abs(request, _safe_reverse("accounts:login", default="/accounts/login/"))
            msg_text = f"Login URL: {login_url}\nUser: {member.email}\nPassword: {new_password}"

            sent = False
            # WhatsApp (best-effort)
            try:
                from khataapp.utils.whatsapp_utils import send_whatsapp_message

                mobile = ""
                try:
                    mobile = (getattr(getattr(member, "khata_profile", None), "mobile", "") or getattr(member, "mobile", "") or "").strip()
                except Exception:
                    mobile = (getattr(member, "mobile", "") or "").strip()
                if mobile:
                    send_whatsapp_message(mobile.lstrip("+"), msg_text)
                    sent = True
            except Exception:
                pass

            # Email (best-effort)
            try:
                from django.core.mail import send_mail
                from django.conf import settings

                from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "") or "no-reply@example.com"
                if member.email:
                    send_mail("Your Login Details", msg_text, from_email, [member.email], fail_silently=True)
                    sent = True
            except Exception:
                pass

            if action == "reset_password":
                messages.success(
                    request,
                    f"Password reset for {member.email}. "
                    + ("Welcome kit sent." if sent else f"New password: {new_password}"),
                )
            else:
                messages.success(
                    request,
                    f"Welcome kit regenerated for {member.email}. "
                    + ("Sent." if sent else f"New password: {new_password}"),
                )
            return redirect("billing:users_edit", user_id=member.id)

    if request.method == "POST":
        form = LinkedBillingUserForm(request.POST, owner=owner, instance=member)
        if form.is_valid():
            member = form.save()

            # Save permission toggles
            blob = getattr(member, "permissions_json", None) or {}
            if not isinstance(blob, dict):
                blob = {}
            for key, _label in permission_toggles:
                posted = (request.POST.get(f"perm__{key}") or "").strip().lower() in {"1", "true", "yes", "on"}
                if posted:
                    blob[key] = True
                else:
                    # keep explicit False to override role defaults if needed
                    blob[key] = False
            member.permissions_json = blob
            member.save(update_fields=["permissions_json"])

            # Save feature overrides (Features & Services)
            features_by_id = {f.id: f for f in features}
            for row in feature_rows:
                fid = int(row["id"])
                f = features_by_id.get(fid)
                if not f:
                    continue
                posted = (request.POST.get(f"feature__{fid}") or "").strip().lower() in {"1", "true", "yes", "on"}
                UserFeatureOverride.objects.update_or_create(
                    user=member,
                    feature=f,
                    defaults={"is_enabled": posted, "note": "manual"},
                )

            messages.success(request, f"User updated: {member.email}")
            return redirect("billing:users_edit", user_id=member.id)
        messages.error(request, "Please fix the errors below.")
    else:
        form = LinkedBillingUserForm(owner=owner, instance=member)

    # Trace + working history (best-effort)
    trace = {
        "owner_id": getattr(owner, "id", None),
        "member_parent_id": getattr(getattr(member, "parent", None), "id", None),
        "children_count": 0,
    }
    try:
        trace["children_count"] = User.objects.filter(parent=member).count()
    except Exception:
        trace["children_count"] = 0

    recent = {
        "parties": [],
        "transactions": [],
        "orders": [],
        "invoices": [],
        "payments": [],
    }
    totals = {
        "parties": 0,
        "transactions": 0,
        "orders": 0,
        "invoices": 0,
        "payments": 0,
    }
    try:
        from khataapp.models import Party, Transaction

        totals["parties"] = Party.objects.filter(owner=member).count()
        totals["transactions"] = Transaction.objects.filter(party__owner=member).count()
        recent["parties"] = list(Party.objects.filter(owner=member).order_by("-id")[:8])
        recent["transactions"] = list(
            Transaction.objects.filter(party__owner=member).select_related("party").order_by("-id")[:12]
        )
    except Exception:
        pass

    try:
        totals["orders"] = Order.objects.filter(user=member).count()
        totals["invoices"] = BillingInvoice.objects.filter(user=member).count()
        # payments can be user-based or order-based in some schemas; billing.models exposes Payment and Order
        payment_field_names = {f.name for f in Payment._meta.get_fields()}
        if "user" in payment_field_names:
            totals["payments"] = Payment.objects.filter(user=member).count()
            recent["payments"] = list(Payment.objects.filter(user=member).order_by("-created_at", "-id")[:10])
        elif "order" in payment_field_names:
            totals["payments"] = Payment.objects.filter(order__user=member).count()
            recent["payments"] = list(Payment.objects.filter(order__user=member).order_by("-created_at", "-id")[:10])
        recent["orders"] = list(Order.objects.filter(user=member).order_by("-created_at", "-id")[:10])
        recent["invoices"] = list(BillingInvoice.objects.filter(user=member).order_by("-created_at", "-id")[:10])
    except Exception:
        pass

    # Built once: the matrix payload is reused by the RBAC card *and* as the key
    # source for the batched ABAC payload, so the Access tab stays a single
    # matrix build + a constant number of ABAC queries (no N+1).
    rbac_payload = _rbac_payload(member)
    abac_ui = _abac_payload_for(member, rbac_payload)

    from apps.platform.identity.models import Branch
    from core_settings.models import BranchRoleAssignment
    if getattr(owner, "is_superuser", False):
        company_branches = list(Branch.objects.filter(is_active=True).order_by("name")[:100])
    else:
        owner_comp = getattr(getattr(owner, "userprofile", None), "company", None)
        company_branches = list(Branch.objects.filter(company=owner_comp, is_active=True).order_by("name")[:100]) if owner_comp else []
    branch_assignments = list(BranchRoleAssignment.objects.filter(user=member).order_by("branch_id"))
    branch_name_map = {str(b.id): b.name for b in company_branches}
    for ba in branch_assignments:
        ba.branch_name = branch_name_map.get(str(ba.branch_id), f"Branch #{ba.branch_id}")

    context = {
        "form": form,
        "mode": "edit",
        "member": member,
        "company_branches": company_branches,
        "branch_assignments": branch_assignments,
        "login_url": _build_abs(request, _safe_reverse("accounts:login", default="/accounts/login/")),
        "portal_links": _allowed_links_for_user(request, member),
        "permission_toggles": [
            {"key": key, "label": label, "enabled": _get_perm_state(member, key)}
            for key, label in permission_toggles
        ],
        "feature_rows": feature_rows,
        "perm_enabled_count": sum(1 for key, _label in permission_toggles if _get_perm_state(member, key)),
        "perm_total_count": len(permission_toggles),
        "feature_enabled_count": sum(1 for f in feature_rows if f.get("effective")),
        "feature_total_count": len(feature_rows),
        "feature_key_to_id": feature_key_to_id,
        "quick_presets": quick_presets,
        "activity": _member_activity_snapshot(member),
        "subscription_events": list(
            SubscriptionHistory.objects.filter(user=member).select_related("plan").order_by("-created_at")[:10]
        ),
        "trace": trace,
        "totals": totals,
        "recent": recent,
        "can_impersonate": True,
        # STEP 2A: read-only APGS permission matrix (kept for backwards compat).
        "apgs_matrix": _apgs_matrix_for(member),
        # STEP 2B-B: interactive Enterprise RBAC payload.
        "rbac": rbac_payload,
        "rbac_matrix_url": _safe_reverse("billing:rbac_matrix", kwargs={"user_id": member.id}),
        "rbac_permissions_url": _safe_reverse("billing:rbac_permissions", kwargs={"user_id": member.id}),
        "rbac_bulk_url": _safe_reverse("billing:rbac_bulk", kwargs={"user_id": member.id}),
        "rbac_reset_url": _safe_reverse("billing:rbac_reset", kwargs={"user_id": member.id}),
        "rbac_role_url": _safe_reverse("billing:rbac_role", kwargs={"user_id": member.id}),
        # STEP 2C-B: visual ABAC payload + endpoints (visual descriptors only,
        # never raw condition JSON).
        "abac": abac_ui,
        "abac_payload_url": _safe_reverse("billing:abac_payload", kwargs={"user_id": member.id}),
        "abac_create_url": _safe_reverse("billing:abac_rule_create", kwargs={"user_id": member.id}),
        "abac_update_url": _safe_reverse("billing:abac_rule_update", kwargs={"user_id": member.id}),
        "abac_delete_url": _safe_reverse("billing:abac_rule_delete", kwargs={"user_id": member.id}),
        "abac_duplicate_url": _safe_reverse("billing:abac_rule_duplicate", kwargs={"user_id": member.id}),
        "abac_test_url": _safe_reverse("billing:abac_test", kwargs={"user_id": member.id}),
        "abac_explain_url": _safe_reverse("billing:abac_explain", kwargs={"user_id": member.id}),
    }
    return render(request, "billing/user_form.html", context)


@login_required
def impersonate_stop(request):
    """
    Restore admin session after view-as-user.
    """
    impersonator_id = request.session.get("impersonator_id")
    if not impersonator_id:
        return redirect("accounts:role_dashboard")

    try:
        impersonator = User.objects.get(id=int(impersonator_id))
    except Exception:
        impersonator = None

    try:
        from django.contrib.auth import login as auth_login
        from django.conf import settings

        if impersonator:
            backend = "django.contrib.auth.backends.ModelBackend"
            try:
                backend = (getattr(settings, "AUTHENTICATION_BACKENDS", None) or [backend])[0]
            except Exception:
                pass
            auth_login(request, impersonator, backend=backend)
    except Exception:
        pass

    return_to = request.session.get("impersonator_return") or reverse("billing:users_manage")
    try:
        del request.session["impersonator_id"]
    except Exception:
        pass
    try:
        del request.session["impersonator_return"]
    except Exception:
        pass

    messages.info(request, "Returned to admin session.")
    return redirect(return_to)


# --------------------------------------------------------------------------------
# WEBHOOK HANDLERS (Razorpay, PhonePe, Dummy)
# --------------------------------------------------------------------------------
@csrf_exempt
def gateway_webhook(request, provider):
    gateway = PaymentGateway.objects.filter(provider=provider, active=True).first()
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        payload = {}

    # ✅ Razorpay
    if provider == "razorpay":
        import hashlib
        import hmac

        webhook_secret = (
            getattr(gateway, "webhook_secret", "")
            or getattr(settings, "RAZORPAY_WEBHOOK_SECRET", "")
            or os.getenv("RAZORPAY_WEBHOOK_SECRET", "")
            or ""
        ).strip()
        sig = (request.META.get("HTTP_X_RAZORPAY_SIGNATURE") or "").strip()
        if not webhook_secret or not sig:
            return HttpResponse(status=400)
        expected_sig = hmac.new(
            webhook_secret.encode("utf-8"),
            request.body or b"",
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected_sig, sig):
            return HttpResponse(status=400)

        payment_entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
        if not isinstance(payment_entity, dict):
            return HttpResponse(status=400)
        payment_id = (payment_entity.get("id") or "").strip()
        order_id = (payment_entity.get("order_id") or "").strip()
        event_name = str(payload.get("event") or "").strip()
        entity_status = str(payment_entity.get("status") or "").strip().lower()

        if (
            event_name != "payment.captured"
            or entity_status != "captured"
            or not order_id.startswith("order_")
            or not payment_id.startswith("pay_")
        ):
            return HttpResponse(status=400)

        invoice_matches = list(BillingInvoice.objects.filter(payment_reference=order_id)[:2])
        if len(invoice_matches) != 1:
            return HttpResponse(status=400)
        invoice = invoice_matches[0]
        if invoice.user_id is None or invoice.plan_id is None or invoice.payment_reference != order_id:
            return HttpResponse(status=400)

        expected_paise = _razorpay_expected_paise(invoice)
        if expected_paise is None:
            return HttpResponse(status=400)
        raw_paid_paise = payment_entity.get("amount")
        if isinstance(raw_paid_paise, bool) or not isinstance(raw_paid_paise, int) or raw_paid_paise <= 0:
            return HttpResponse(status=400)
        paid_paise = raw_paid_paise
        paid_currency = str(payment_entity.get("currency") or "").strip().upper()
        if paid_paise != expected_paise or paid_currency != "INR":
            return HttpResponse(status=400)

        with transaction.atomic():
            updated = BillingInvoice.objects.filter(id=invoice.id, paid=False).update(
                paid=True,
                status="paid",
                payment_reference=payment_id or invoice.payment_reference,
            )
            if updated > 0:
                Subscription.objects.filter(invoice=invoice).update(status="active", start_date=timezone.now())
        return HttpResponse(status=200)

    # ✅ PhonePe
    if provider == "phonepe":
        invoice_number = payload.get("transactionId")
        status = payload.get("status")
        invoice = BillingInvoice.objects.filter(number=invoice_number).first()
        if invoice and status == "SUCCESS":
            invoice.paid = True
            invoice.save(update_fields=["paid"])
            Subscription.objects.filter(invoice=invoice).update(status="active", start_date=timezone.now())
            return HttpResponse(status=200)
        return HttpResponse(status=400)

    # ✅ Dummy
    if provider == "dummy":
        if not getattr(settings, "PAYMENT_DEMO_MODE", False):
            return HttpResponse(status=403)
        inv_id = payload.get("invoice_id")
        invoice = BillingInvoice.objects.filter(id=inv_id).first()
        if not invoice:
            return HttpResponse(status=404)
        if payload.get("status") in ("paid", "success"):
            invoice.paid = True
            invoice.payment_reference = payload.get("payment_ref", "dummy")
            invoice.save(update_fields=["paid", "payment_reference"])
            Subscription.objects.filter(invoice=invoice).update(status="active", start_date=timezone.now())
        else:
            invoice.paid = False
            invoice.save(update_fields=["paid"])
            Subscription.objects.filter(invoice=invoice).update(status="cancelled")
        return HttpResponse(status=200)

    return HttpResponse(status=400)


# --------------------------------------------------------------------------------
# PLAN UPGRADE / MANAGEMENT REDIRECTS (CENTRALIZED TO /billing/choose-plan/)
# --------------------------------------------------------------------------------
@login_required
def upgrade_plan(request):
    """
    Backward-compatible redirect: sends /billing/upgrade/ to centralized /billing/choose-plan/
    """
    return redirect("billing:choose_plan")


@login_required
def plan_management(request):
    """
    Backward-compatible redirect: sends /billing/plan-management/ to centralized /billing/choose-plan/
    """
    return redirect("billing:choose_plan")


@login_required
@require_POST
def start_upgrade(request, plan_id):
    plan = get_object_or_404(Plan, id=plan_id, active=True)
    if plan.is_free or plan.price == 0:
        upgrade_subscription(request.user, plan)
        messages.success(request, f"'{plan.name}' activated.")
        return redirect("billing:dashboard")

    invoice = BillingInvoice.objects.create(
        user=request.user,
        plan=plan,
        amount=plan.price_monthly or plan.price,
        status="unpaid",
    )
    SubscriptionHistory.objects.create(
        user=request.user,
        plan=plan,
        event_type="payment",
        details={"invoice_id": invoice.id, "source": "start_upgrade"},
    )
    return redirect(f"/billing/checkout/?plan_id={plan.id}")


# --------------------------------------------------------------------------------
# ADMIN FEATURE MATRIX
# --------------------------------------------------------------------------------
@login_required
def feature_matrix(request):
    if not request.user.is_staff and not request.user.is_superuser:
        return HttpResponse("Admin access required", status=403)
    sync_feature_registry()
    plans = Plan.objects.filter(active=True).order_by("price_monthly", "price")
    features = FeatureRegistry.objects.filter(active=True)
    matrix = {}
    for plan in plans:
        enabled = set(
            PlanFeature.objects.filter(plan=plan, enabled=True).values_list("feature_id", flat=True)
        )
        matrix[plan.id] = enabled
    return render(request, "billing/feature_matrix.html", {
        "plans": plans,
        "features": features,
        "matrix": matrix,
    })


@login_required
@require_POST
def feature_matrix_save(request):
    if not request.user.is_staff and not request.user.is_superuser:
        return HttpResponse("Admin access required", status=403)
    sync_feature_registry()
    payload = json.loads(request.body.decode("utf-8"))
    plan_id = payload.get("plan_id")
    feature_ids = payload.get("feature_ids", [])
    plan = get_object_or_404(Plan, id=plan_id)
    PlanFeature.objects.filter(plan=plan).exclude(feature_id__in=feature_ids).delete()
    for feature_id in feature_ids:
        PlanFeature.objects.update_or_create(
            plan=plan,
            feature_id=feature_id,
            defaults={"enabled": True},
        )
    return HttpResponse(status=204)


# --------------------------------------------------------------------------------
# COMMERCE DASHBOARD (Normal User Side)
# --------------------------------------------------------------------------------
@login_required
def commerce_dashboard(request):
    """
    Display commerce data if user's plan allows.
    Free plan → view-only mode
    Paid plan → full access
    """
    user = request.user
    try:
        from billing.services import get_effective_plan

        plan = get_effective_plan(user)
    except Exception:
        profile = getattr(user, "userprofile", None)
        plan = getattr(profile, "plan", None)

    is_paid = bool(plan and not getattr(plan, "is_free", False))

    invoices_qs = BillingInvoice.objects.filter(user=user)
    orders_qs = Order.objects.filter(user=user)
    order_items_qs = OrderItem.objects.filter(order__user=user)

    payment_field_names = {f.name for f in Payment._meta.get_fields()}
    if "user" in payment_field_names:
        payments_qs = Payment.objects.filter(user=user)
    elif "order" in payment_field_names:
        payments_qs = Payment.objects.filter(order__user=user)
    else:
        payments_qs = Payment.objects.none()

    threads_qs = ChatThread.objects.filter(Q(user1=user) | Q(user2=user))
    chats_qs = ChatMessage.objects.filter(thread__in=threads_qs).select_related("thread", "sender")

    context = {
        "is_paid": is_paid,
        "plan": plan,
        "invoices": invoices_qs,
        "payments": payments_qs,
        "orders": orders_qs,
        "order_items": order_items_qs,
        "warehouses": Warehouse.objects.all(),
        "stocks": Stock.objects.all(),
        "chats": chats_qs,
        "threads": threads_qs,
        "notifications": Notification.objects.filter(user=user),
        "portals": PartyPortal.objects.all(),
    }

    return render(request, "billing/commerce_dashboard.html", context)


@login_required
def billing_history(request):
    invoices = BillingInvoice.objects.filter(user=request.user).order_by("-created_at")
    subscriptions = Subscription.objects.filter(user=request.user).order_by("-created_at")
    events = SubscriptionHistory.objects.filter(user=request.user).order_by("-created_at")[:50]
    return render(request, "billing/history.html", {
        "invoices": invoices,
        "subscriptions": subscriptions,
        "events": events,
    })


@login_required
def users_detail(request, user_id: int):
    owner = request.user
    if not _can_manage_linked_users(owner):
        return HttpResponse("Forbidden", status=403)
    if getattr(owner, "is_superuser", False) or getattr(owner, "is_staff", False):
        member = get_object_or_404(User, id=int(user_id))
    else:
        member = get_object_or_404(User, id=int(user_id), parent=owner)

    from core_settings.models import BranchRoleAssignment
    from core_settings.company_views import TenantMembership
    memberships = list(TenantMembership.objects.filter(user=member).select_related("company", "branch"))
    branch_assignments = list(BranchRoleAssignment.objects.filter(user=member))

    return render(
        request,
        "billing/user_detail.html",
        {
            "member": member,
            "memberships": memberships,
            "branch_assignments": branch_assignments,
        },
    )
