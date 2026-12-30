"""
Authoritative Business / Tenant Context & Permission Enforcement Helpers.

Consolidates owner resolution (parent chain + explicit owner + active TenantMembership)
and layered RBAC / APGS / ABAC evaluation without introducing a second permission system.
"""
from __future__ import annotations

import logging
from typing import Any, Iterable, Optional, Sequence, Tuple

from django.contrib.auth import get_user_model
from django.core.cache import cache

from saas.utils.permissions import (
    LEGACY_PERMISSION_FALSY,
    LEGACY_PERMISSION_MISSING,
    canonical_permission_key,
    legacy_permission_value,
)

logger = logging.getLogger(__name__)
User = get_user_model()

RESTRICTED_PRIMARY_ROLES = frozenset(
    {"staff", "billing", "warehouse", "accounts", "manager", "vendor", "agent", "operator"}
)
RESTRICTED_BILLING_TYPES = frozenset({"sub_user", "field_agent", "ai_agent", "supplier", "vendor", "customer"})


def resolve_business_owner(user: Any) -> Optional[Any]:
    """
    Resolve the authoritative tenant/business owner User for *user*.

    Resolution order:
    1. Walk ``user.parent`` hierarchy to the root owner (cycle-safe, max 5 hops).
    2. Respect an attached ``user.owner`` override if present on the user object.
    3. Resolve via active non-owner ``TenantMembership`` (``tenant.owner``).
    4. Fall back to ``user`` itself (standalone business owner).
    """
    if not user or not getattr(user, "is_authenticated", False):
        return None

    # 1. Walk parent hierarchy safely (handles billing / khata sub-users)
    current = user
    seen_ids = set()
    hops = 0
    while getattr(current, "parent_id", None) and hops < 5:
        uid = getattr(current, "id", None)
        if uid in seen_ids:
            break
        if uid is not None:
            seen_ids.add(uid)
        parent = getattr(current, "parent", None)
        if not parent or getattr(parent, "id", None) == uid:
            break
        current = parent
        hops += 1

    if current is not user:
        return current

    # 2. Attached owner property if explicitly provided
    attached_owner = getattr(user, "owner", None)
    if attached_owner is not None and getattr(attached_owner, "id", None):
        if attached_owner.id != getattr(user, "id", None):
            return resolve_business_owner(attached_owner)
        return attached_owner

    # 3. Active TenantMembership (non-owner member mapped to tenant.owner)
    user_id = getattr(user, "id", None)
    if user_id:
        try:
            from apps.platform.identity.models import TenantMembership

            membership = (
                TenantMembership.objects.select_related("tenant", "tenant__owner")
                .filter(
                    user_id=user_id,
                    is_active=True,
                    tenant__status="active",
                    tenant__owner__isnull=False,
                )
                .order_by("-is_owner", "id")
                .first()
            )
            if membership and not membership.is_owner and membership.tenant and membership.tenant.owner:
                if membership.tenant.owner_id != user_id:
                    return membership.tenant.owner
        except Exception:
            # Identity tables may not be migrated in minimal test harnesses
            pass

    return user


def get_owner_from_request(request: Any) -> Optional[Any]:
    """Extract the resolved business owner from a Django/DRF request."""
    if request is None:
        return None
    return resolve_business_owner(getattr(request, "user", None))


def resolve_tenant_user_ids(owner: Any) -> list[int]:
    """
    Return all user IDs belonging to *owner*'s business (the owner itself, active
    child sub-users via ``parent``, and active ``TenantMembership`` users under
    tenants owned by *owner*). Used when filtering models that only store ``created_by``.
    """
    owner_id = getattr(owner, "id", None)
    if not owner_id:
        return []

    ids = {int(owner_id)}
    try:
        child_ids = User.objects.filter(parent_id=owner_id, is_active=True).values_list("id", flat=True)
        ids.update(int(x) for x in child_ids)
    except Exception:
        pass

    try:
        from apps.platform.identity.models import TenantMembership

        member_ids = TenantMembership.objects.filter(
            tenant__owner_id=owner_id,
            is_active=True,
            tenant__status="active",
        ).values_list("user_id", flat=True)
        ids.update(int(x) for x in member_ids if x)
    except Exception:
        pass

    return sorted(ids)


def is_restricted_or_subuser(user: Any) -> bool:
    """
    True when *user* is a sub-user, non-owner TenantMembership user, or carries an
    employee/restricted role rather than being the standalone business owner.
    """
    if not user or not getattr(user, "is_authenticated", False):
        return True
    if getattr(user, "is_superuser", False):
        return False
    if getattr(user, "parent_id", None) is not None:
        return True
    if getattr(user, "owner_id", None) is not None and getattr(user, "owner_id", None) != getattr(user, "id", None):
        return True

    primary = (getattr(user, "primary_role", "") or "").strip().lower()
    if primary in RESTRICTED_PRIMARY_ROLES:
        return True

    b_role = (getattr(user, "billing_role_type", "") or "").strip().lower()
    if b_role in RESTRICTED_BILLING_TYPES:
        return True

    user_id = getattr(user, "id", None)
    if user_id:
        try:
            from apps.platform.identity.models import TenantMembership

            has_non_owner = TenantMembership.objects.filter(
                user_id=user_id,
                is_active=True,
                is_owner=False,
                tenant__status="active",
            ).exclude(tenant__owner_id=user_id).exists()
            if has_non_owner:
                return True
        except Exception:
            pass

    return False


def _has_explicit_apgs_or_legacy_deny(user: Any, perm_key: str, seller_id: Optional[int]) -> bool:
    """Return True if APGS or permissions_json explicitly denies *perm_key*."""
    canonical = canonical_permission_key(perm_key)
    if not canonical:
        return True

    try:
        from saas.utils.apgs import APGS_DENY, apgs_decision

        if apgs_decision(user, canonical, seller_id=seller_id) == APGS_DENY:
            return True
    except Exception:
        pass

    try:
        blob = getattr(user, "permissions_json", None) or {}
        if isinstance(blob, dict):
            val = legacy_permission_value(blob, perm_key)
            if val is not LEGACY_PERMISSION_MISSING and val in LEGACY_PERMISSION_FALSY:
                return True
    except Exception:
        pass

    return False


def _abac_allows(user: Any, perm_key: str, *, resource: Any = None, seller_id: Optional[int] = None) -> bool:
    """Evaluate object/request-aware ABAC constraints over an allowed RBAC decision."""
    canonical = canonical_permission_key(perm_key)
    if not canonical:
        return False
    try:
        from enterprise_control.abac_service import get_effective_abac_decision

        res = get_effective_abac_decision(
            "allow",
            user,
            canonical,
            resource=resource,
            seller_id=seller_id,
        )
        return getattr(res, "final_decision", "allow") == "allow"
    except Exception as exc:
        logger.debug("ABAC check skipped on internal fallback: %s", exc)
        return True


def authorize_user_permission(
    user: Any,
    perm_keys: Sequence[str] | str,
    *,
    request: Any = None,
    resource: Any = None,
    seller_id: Optional[int] = None,
) -> Tuple[bool, str]:
    """
    Evaluate RBAC + APGS + ABAC cleanly without inventing a second permission engine.

    - Anonymous / inactive users -> denied.
    - Superusers -> allowed (audit inspection policy).
    - Explicit APGS DENY or explicit permissions_json False on any checked key -> denied.
    - Sub-users / restricted employees -> must be granted via ``user.has_permission(key)``
      AND pass object-level ``get_effective_abac_decision(..., resource=resource)``.
    - Root business owners (``parent is None`` and not restricted/non-owner member) ->
      allowed unless blocked by explicit APGS/legacy deny or an ABAC rule.
    """
    if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", True):
        return False, "unauthenticated"

    if getattr(user, "is_superuser", False):
        return True, "superuser"

    keys: Iterable[str] = (perm_keys,) if isinstance(perm_keys, str) else tuple(perm_keys or ())
    keys_list = [k.strip() for k in keys if k and str(k).strip()]
    if not keys_list:
        return False, "no_permission_key_configured"

    sid = seller_id if seller_id is not None else getattr(user, "seller_id", None)

    # 1. Explicit APGS/legacy deny or ABAC deny always wins across candidate keys
    for key in keys_list:
        if _has_explicit_apgs_or_legacy_deny(user, key, sid):
            return False, f"explicit_deny:{key}"
        if not _abac_allows(user, key, resource=resource, seller_id=sid):
            return False, f"abac_deny:{key}"

    # 2. Sub-users / restricted roles require an explicit grant + object ABAC check
    if is_restricted_or_subuser(user):
        for key in keys_list:
            granted = False
            if hasattr(user, "has_permission"):
                granted = bool(user.has_permission(key))
            if granted and _abac_allows(user, key, resource=resource, seller_id=sid):
                return True, f"rbac_apgs_abac:{key}"
        return False, "missing_permission"

    # 3. Root business owner (non-staff or staff root owner)
    # Staff / root owners still must satisfy applicable ABAC object/scope rules.
    for key in keys_list:
        if not _abac_allows(user, key, resource=resource, seller_id=sid):
            return False, f"abac_deny:{key}"

    return True, "business_owner"


def check_user_can_view_advanced_ids(user: Any) -> bool:
    """Restrict internal DB PK exposure strictly to admins, superusers, staff, or explicit APGS allow."""
    if not user or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False) or getattr(user, "is_staff", False):
        return True
    try:
        from saas.utils.apgs import APGS_ALLOW, apgs_decision

        sid = getattr(user, "seller_id", None)
        if apgs_decision(user, "admin_advanced_inspect", seller_id=sid) == APGS_ALLOW:
            return _abac_allows(user, "admin_advanced_inspect", seller_id=sid)
    except Exception:
        pass
    return False


def build_inspect_cache_key(
    *,
    user_id: int,
    owner_id: int,
    mode: str,
    entity_type: str,
    entity_id: Any,
    page: int = 1,
    scope: str = "erp",
) -> str:
    """
    Build a strictly tenant- and user-isolated cache key.
    Also incorporates a per-user/owner permission cache epoch if available.
    """
    perm_ver = cache.get(f"billentra:perm_ver:u{user_id}", 1)
    return (
        f"billentra:inspect:{scope}:u{user_id}:o{owner_id}:pv{perm_ver}:"
        f"{mode}:{entity_type}:{entity_id}:p{page}"
    )
