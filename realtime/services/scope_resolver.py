"""
realtime/services/scope_resolver.py

Authoritative Event Delivery Scope Resolver for Billentra ERP.
Enforces multi-tier multi-tenant delivery:
1. Tenant/Company Scope: When users belong to an active platform Tenant/Company (Apex Corp, etc.),
   they receive company-wide events: `tenant_erp_company_{company_id}` and `tenant_erp_{tenant_id}`.
2. User/Owner Scope: In single-user or sole-proprietor mode (or when no TenantMembership exists),
   events scope to `tenant_erp_user_{user_id}` or `tenant_erp_{owner_id}`.
3. Branch Scope: Where branch-level isolation is configured, branch events are restricted to `tenant_erp_branch_{branch_id}`.
"""

from __future__ import annotations
import logging
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


def resolve_user_event_groups(user: Any) -> Dict[str, Any]:
    """
    Resolves all authoritative event groups an authenticated user is permitted to listen to.
    Returns:
    {
        "primary_group": str,
        "allowed_groups": List[str],
        "tenant_id": Optional[str],
        "company_id": Optional[str],
        "branch_id": Optional[str],
        "user_id": int,
        "is_superuser": bool,
    }
    """
    if not user or not user.is_authenticated:
        return {
            "primary_group": "",
            "allowed_groups": [],
            "tenant_id": None,
            "company_id": None,
            "branch_id": None,
            "user_id": 0,
            "is_superuser": False,
        }

    user_id = user.id
    is_super = getattr(user, "is_superuser", False)
    
    # Check parent relationship for staff/child users in standard billing/accounts
    root_owner_id = getattr(user, "parent_id", None) or user_id

    tenant_id = None
    company_id = None
    branch_id = None
    
    allowed_groups = []
    
    # 1. Check Platform Identity TenantMembership
    try:
        from apps.platform.identity.models import TenantMembership
        membership = TenantMembership.objects.filter(
            user_id=user_id,
            is_active=True,
            tenant__status="active"
        ).select_related("tenant", "company", "branch").first()

        if membership:
            tenant_id = str(membership.tenant_id)
            if membership.company_id:
                company_id = str(membership.company_id)
            if membership.branch_id:
                branch_id = str(membership.branch_id)
    except Exception as e:
        logger.debug(f"[resolve_user_event_groups] TenantMembership check failed: {e}")

    # 2. Build permitted groups
    # Every user can always receive events specifically addressed to their user ID or their root owner
    user_group = f"tenant_erp_user_{user_id}"
    allowed_groups.append(user_group)
    
    # Backward compatible group for Step 73.47: `tenant_erp_{user.id}`
    legacy_user_group = f"tenant_erp_{user_id}"
    if legacy_user_group not in allowed_groups:
        allowed_groups.append(legacy_user_group)

    if root_owner_id != user_id:
        allowed_groups.append(f"tenant_erp_{root_owner_id}")
        allowed_groups.append(f"tenant_erp_user_{root_owner_id}")

    # If associated with platform Company & Tenant, allow Company and Tenant groups
    if company_id:
        allowed_groups.append(f"tenant_erp_company_{company_id}")
    if tenant_id:
        allowed_groups.append(f"tenant_erp_tenant_{tenant_id}")
        allowed_groups.append(f"tenant_erp_{tenant_id}")
    if branch_id:
        allowed_groups.append(f"tenant_erp_branch_{branch_id}")

    # Primary group determination
    if company_id:
        primary_group = f"tenant_erp_company_{company_id}"
    elif tenant_id:
        primary_group = f"tenant_erp_tenant_{tenant_id}"
    else:
        primary_group = f"tenant_erp_{root_owner_id}"

    return {
        "primary_group": primary_group,
        "allowed_groups": list(dict.fromkeys(allowed_groups)),  # unique preserved
        "tenant_id": tenant_id,
        "company_id": company_id,
        "branch_id": branch_id,
        "user_id": user_id,
        "root_owner_id": root_owner_id,
        "is_superuser": is_super,
    }


def resolve_publish_groups(
    tenant_or_user_id: Any,
    company_id: Optional[str] = None,
    branch_id: Optional[str] = None
) -> List[str]:
    """
    Given a target tenant_or_user_id, company_id, and/or branch_id,
    determines all Channels groups that should receive the published event.
    """
    groups = []
    
    # If explicit company_id provided
    if company_id:
        groups.append(f"tenant_erp_company_{company_id}")

    # If explicit branch_id provided
    if branch_id:
        groups.append(f"tenant_erp_branch_{branch_id}")

    # Check if tenant_or_user_id is numeric (Django User PK) or UUID (Tenant PK)
    raw_id_str = str(tenant_or_user_id)
    groups.append(f"tenant_erp_{raw_id_str}")
    groups.append(f"tenant_erp_user_{raw_id_str}")

    # If it's a User ID, check if they have a company membership to broadcast to colleagues
    if isinstance(tenant_or_user_id, int) or raw_id_str.isdigit():
        try:
            from apps.platform.identity.models import TenantMembership
            m = TenantMembership.objects.filter(
                user_id=int(raw_id_str),
                is_active=True,
                tenant__status="active"
            ).first()
            if m:
                if m.company_id:
                    groups.append(f"tenant_erp_company_{m.company_id}")
                if m.tenant_id:
                    groups.append(f"tenant_erp_tenant_{m.tenant_id}")
                    groups.append(f"tenant_erp_{m.tenant_id}")
                if m.branch_id:
                    groups.append(f"tenant_erp_branch_{m.branch_id}")
        except Exception:
            pass

    return list(dict.fromkeys(groups))
