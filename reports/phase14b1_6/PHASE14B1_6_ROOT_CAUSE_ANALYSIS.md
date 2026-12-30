# PHASE 14B-1.6: ROOT CAUSE ANALYSIS REPORT (GAP-01)

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1.6 — P1 GAP-01 Live Feed Security Remediation  
**Status:** Remediated & Verified  

---

## 1. Vulnerability Summary

- **Identifier:** `GAP-01`
- **Severity:** **P1 — High Severity**
- **Vulnerable Component:** `GET /api/orders/live-feed/`
- **File Location:** `commerce/views.py` (Line 3523)
- **Vulnerability Class:** CWE-285 (Improper Authorization) / CWE-306 (Missing Authentication for Critical Function) / IDOR (Insecure Direct Object Reference)

---

## 2. Root Cause Discovery

In the original implementation:
```python
@require_GET
def api_orders_live_feed(request):
    owner_id = request.GET.get("owner_id")
    owner = None
    if request.user.is_authenticated:
        owner = request.user
    if not owner and owner_id:
        owner = User.objects.filter(id=owner_id).first()

    if not owner:
        return JsonResponse({"error": "owner not resolved"}, status=400)
    ...
```

### Flaws Identified:
1. **Fallback to Unauthenticated Param:** If `request.user` was not authenticated, the view checked whether an `owner_id` query parameter was supplied (`if not owner and owner_id:`).
2. **Arbitrary User Lookup:** It loaded the User matching `id=owner_id` from the database without verifying session credentials or API tokens.
3. **Data Disclosure:** It returned live orders, customer names, phone numbers, and daily revenue statistics belonging to that user.
4. **Non-DRF Exemption:** Because this endpoint was authored as a standard Django function with `@require_GET` rather than deriving from DRF's `APIView`, it bypassed DRF's global `IsAuthenticated` default setting.

---

## 3. Remediation Strategy

The view was refactored with minimal diff:
1. Decorated with `@login_required` to block anonymous callers at the gate.
2. Parameter validation: If `owner_id` is supplied, non-superuser callers are validated against `TenantMembership` co-tenancy and role checks (`erp_can_edit`).
3. Normal authenticated users only access their own orders. Unauthorized cross-user requests are rejected with **HTTP 403 Forbidden**.

