# PHASE 14B-1.7: PERMISSION SEMANTICS AUDIT REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1.7 — Independent GAP-01 Acceptance Audit  
**Target View:** `commerce.views.api_orders_live_feed`  
**Role Logic:** `accounts.roles.erp_can_edit`  
**Audit Date:** 2026-11-11  

---

## 1. Executive Summary

This report analyzes the permission semantics applied in `api_orders_live_feed`. Specifically, it examines the condition:
```python
if is_co_tenant and (user.is_staff or erp_can_edit(user)):
```
and audits whether using `erp_can_edit` is semantically appropriate for authorizing a user to *read* another user's live order feed.

---

## 2. Role and Permission Architecture in `accounts/roles.py`

In `accounts/roles.py`, roles are structured monotonically:
```python
class Role(models.TextChoices):
    SUPERADMIN = "superadmin", "Superadmin"
    ADMIN = "admin", "Admin"
    MANAGER = "manager", "Manager"
    AGENT = "agent", "Agent"
    VIEWER = "viewer", "Viewer"
```

The permission helper functions evaluate as follows:
- `can_view(user)`: Returns `user.is_authenticated`. In other words, *any* logged-in user has base view privileges for their own records.
- `erp_can_edit(user)`: Checks if the user is `is_staff`, `is_superuser`, or has `role >= Role.AGENT` (or `Role.MANAGER` depending on model configuration). In practice, `erp_can_edit` designates staff members with active operational/administrative management capabilities.
- `can_delete(user)`: Checks if the user is `is_superuser` or has `role >= Role.ADMIN`.

---

## 3. Semantic Analysis: Read Delegation vs Edit Permission

### 3.1 Why `can_view` Could Not Be Used Alone
If the check had simply used `can_view(user)`:
- Any co-tenant employee (e.g. a low-level cashier, intern, or viewer) would have been able to query `?owner_id=<manager_id>` or `?owner_id=<peer_id>` and view their peers' order stream.
- This would have failed the principle of least privilege, opening lateral data inspection among subordinates.

### 3.2 Why `erp_can_edit` Was Selected
- `erp_can_edit(user)` restricts the cross-user inspection privilege strictly to authorized operators, supervisors, and managers who possess administrative modification privileges within that tenant.
- Lower-tier viewers and restricted accounts cannot peer into another user's live stream.

### 3.3 Semantic Nuance & Recommendation
- **Semantic Distinction**: While `erp_can_edit` is effective as a gatekeeper, delegating cross-user *read* inspection through an *edit* permission check is an architectural proxy rather than a dedicated read-delegation permission (e.g. `erp_can_view_all_orders` or `can_audit_tenant_orders`).
- **Verdict & Condition**: **ACCEPTED WITH CONDITION**. The implementation is secure and prevents unauthorized lateral access. In Phase 14B-2 or during RBAC normalization, a discrete permission `can_view_organization_orders` should be introduced in `accounts/roles.py` to decouple edit rights from cross-user read-delegation rights.

