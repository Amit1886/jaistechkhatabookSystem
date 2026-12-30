from __future__ import annotations

import logging
from typing import Optional

try:
    from saas.utils.apgs import apgs_decision, APGS_ALLOW, APGS_DENY, APGS_NO_DECISION
except ImportError:
    apgs_decision = None
    APGS_ALLOW = "allow"
    APGS_DENY = "deny"
    APGS_NO_DECISION = "no_decision"

try:
    from enterprise_control.abac_service import get_effective_abac_decision, ABACDecision
except ImportError:
    get_effective_abac_decision = None

try:
    from billing.services import user_has_feature
except ImportError:
    user_has_feature = None

logger = logging.getLogger(__name__)


def evaluate_page_access(user, page_or_feature: str, *, request=None, seller_id: Optional[int] = None) -> bool:
    """
    Unified authorization evaluator:
    1. Superuser / staff bypass for privileged pages.
    2. Django permissions (perm:app.codename).
    3. APGS / RBAC granular evaluation (saas.utils.apgs).
    4. ABAC constraint evaluation (enterprise_control.abac_service).
    5. Billing feature / Plan entitlements (billing.services).
    """
    if not user or not getattr(user, "is_authenticated", False):
        return False

    privileged = bool(getattr(user, "is_staff", False) or getattr(user, "is_superuser", False))
    if privileged:
        return True

    feature = page_or_feature.strip() if isinstance(page_or_feature, str) else ""
    if not feature:
        return True

    # 1. Django model permission syntax: perm:<app>.<codename>
    if feature.startswith("perm:"):
        return bool(user.has_perm(feature[5:]))

    # 2. APGS / RBAC check if supported
    if apgs_decision is not None:
        sid = seller_id or getattr(user, "seller_id", None)
        decision = apgs_decision(user, feature, seller_id=sid)
        if decision == APGS_DENY:
            return False
        if decision == APGS_ALLOW:
            # Check ABAC constraints if request is present
            if get_effective_abac_decision is not None and request is not None:
                try:
                    abac_res = get_effective_abac_decision(
                        actor=user,
                        permission_node=feature,
                        request=request,
                        seller_id=sid
                    )
                    if hasattr(abac_res, 'allowed') and not abac_res.allowed:
                        return False
                except Exception as e:
                    logger.debug("ABAC check ignored due to: %s", e)
            return True

    # 3. Fallback to Billing plan feature entitlement
    if user_has_feature is not None:
        try:
            return bool(user_has_feature(user, feature))
        except Exception:
            return False

    return True

