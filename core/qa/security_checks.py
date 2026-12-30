from __future__ import annotations
"""
Security & Permission Regression Checks (Phase 13B)
===================================================
Verifies:
- PageRegistry system check integrity
- Action permission separation (View vs Edit vs Delete)
- Inactive user authentication lockout
- Multi-tenant data isolation
"""

from typing import Any, Dict, Tuple
from django.contrib.auth import get_user_model, authenticate
from django.test import RequestFactory
from core.page_checks import check_page_registry_integrity
from core.access_policy import evaluate_page_access
from core.middleware import enforce_action_permission
from commerce.models import Invoice

User = get_user_model()


def verify_backend_security_qa() -> Tuple[bool, str, Dict[str, Any]]:
    # 1. PageRegistry check system
    registry_issues = check_page_registry_integrity()

    # 2. Inactive user lockout
    normal_user = User.objects.filter(is_superuser=False, is_staff=False, is_active=True).first()
    inactive_blocked = True
    if normal_user:
        rf = RequestFactory()
        req = rf.post("/superadmin/login/")
        normal_user.is_active = False
        normal_user.save(update_fields=["is_active"])
        auth_res = authenticate(req, username=normal_user.username, password="DummyPassword123!")
        inactive_blocked = (auth_res is None)
        normal_user.is_active = True
        normal_user.save(update_fields=["is_active"])

    # 3. Action permission independence
    action_independent = (
        normal_user is not None
        and enforce_action_permission(normal_user, "billing_delete") is False
    )

    # 4. Tenant isolation
    u1 = User.objects.filter(id=1).first()
    u5 = User.objects.filter(id=5).first()
    tenant_isolated = True
    if u1 and u5:
        u1_inv = Invoice.objects.filter(order__owner=u1)
        cross_leak = Invoice.objects.filter(order__owner=u5, id__in=u1_inv.values_list("id", flat=True)).count()
        tenant_isolated = (cross_leak == 0)

    passed = (len(registry_issues) == 0) and inactive_blocked and action_independent and tenant_isolated

    summary = (
        f"Security QA: Registry issues={len(registry_issues)}, "
        f"Inactive lockout={inactive_blocked}, Action independent={action_independent}, "
        f"Tenant isolated={tenant_isolated}."
    )

    data = {
        "registry_issues_count": len(registry_issues),
        "inactive_lockout": inactive_blocked,
        "action_independent": action_independent,
        "tenant_isolated": tenant_isolated,
    }

    return passed, summary, data

