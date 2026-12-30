# PHASE 14B-1.7: OWNER AUTHORIZATION & MULTI-TENANCY AUDIT REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1.7 — Independent GAP-01 Acceptance Audit  
**Target View:** `commerce.views.api_orders_live_feed`  
**Target Route:** `GET /api/orders/live-feed/`  
**Audit Date:** 2026-11-11  

---

## 1. Executive Summary

This report evaluates the authorization logic implemented to fix `GAP-01` (Insecure Direct Object Reference / IDOR vulnerability where an attacker could supply `?owner_id=<victim_id>` to view orders and customer phone numbers).

---

## 2. Authorization Logic Decomposition

Lines 3532–3564 of `commerce/views.py`:
```python
if owner_id_param:
    try:
        target_id = int(owner_id_param)
    except (ValueError, TypeError):
        return JsonResponse({"error": "Invalid owner_id"}, status=400)

    if target_id == user.id:
        owner = user
    elif user.is_superuser:
        owner = User.objects.filter(id=target_id).first()
        if not owner:
            return JsonResponse({"error": "Target owner not found"}, status=404)
    else:
        # Check tenant-level authorization for organization managers/admins
        from apps.platform.identity.models import TenantMembership
        user_tenants = TenantMembership.objects.filter(
            user=user, is_active=True
        ).values_list("tenant_id", flat=True)

        is_co_tenant = TenantMembership.objects.filter(
            user_id=target_id, tenant_id__in=user_tenants, is_active=True
        ).exists()

        if is_co_tenant and (user.is_staff or erp_can_edit(user)):
            owner = User.objects.filter(id=target_id).first()
            if not owner:
                return JsonResponse({"error": "Target owner not found"}, status=404)
        else:
            return JsonResponse({"error": "Unauthorized owner access"}, status=403)
else:
    owner = user
```

---

## 3. Authorization Matrix & Boundary Verification

| Scenario | Calling User Identity | Target `owner_id` | Authorization Relationship | HTTP Status | Response Payload | Verdict |
|---|---|---|---|---|---|---|
| **Default Self Scoping** | Regular User A | None (omitted) | Caller `user` | `200 OK` | User A's orders | **PASS** (Zero cross-user exposure) |
| **Explicit Self Scoping** | Regular User A | `A.id` | Caller `user` | `200 OK` | User A's orders | **PASS** |
| **Unauthorized Peer IDOR** | Regular User A | `B.id` (peer user) | Distinct users, no co-tenant manager role | `403 Forbidden` | `{"error": "Unauthorized owner access"}` | **PASS** (IDOR successfully blocked) |
| **Invalid Format Injection** | Any user | `'abc'`, `''`, `'<script>'` | Not integer-convertible | `400 Bad Request` | `{"error": "Invalid owner_id"}` | **PASS** |
| **Superuser Delegation** | Superuser | `A.id` | Platform Administrator | `200 OK` | User A's orders | **PASS** (Superuser operational visibility preserved) |
| **Superuser Non-Existent** | Superuser | `99999` (absent user) | User not found in system | `404 Not Found` | `{"error": "Target owner not found"}` | **PASS** |
| **Cross-Tenant IDOR Attempt** | Tenant 1 User | Tenant 2 User ID | No overlapping active `TenantMembership` | `403 Forbidden` | `{"error": "Unauthorized owner access"}` | **PASS** (Multi-tenant isolation verified) |
| **Co-Tenant Staff Delegation** | Tenant 1 Manager (`erp_can_edit`) | Tenant 1 Agent User ID | Same tenant, active membership, manager role | `200 OK` | Target agent's orders | **PASS** (Managerial oversight preserved) |
| **Co-Tenant Subordinate Unauthorized** | Tenant 1 Agent (Read-only) | Tenant 1 Manager ID | Same tenant, but lacks `is_staff` / `erp_can_edit` | `403 Forbidden` | `{"error": "Unauthorized owner access"}` | **PASS** |

---

## 4. Architectural Verification

1. **Defense-in-Depth**:
   - Authentication is validated prior to inspecting parameters.
   - Type coercion (`int(owner_id_param)`) catches type/SQL/injection anomalies.
   - If `owner_id` is omitted, the scope defaults strictly to `request.user`.
   - Access to other user identifiers requires dual-tier verification: common active tenant membership **AND** elevated managerial capability (`is_staff` or `erp_can_edit`).
2. **Audit Conclusion**: The IDOR vulnerability `GAP-01` is eliminated.

