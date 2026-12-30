# PHASE 14B-1.6: TENANT & BRANCH ISOLATION AUDIT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1.6 — P1 GAP-01 Live Feed Security Remediation  
**Status:** Verified  

---

## 1. Executive Summary

This report assesses how tenant scoping and branch boundaries are maintained during live feed queries.

---

## 2. Multi-Tenant Scoping Mechanism

1. **Active Membership Scoping:**
   - Rather than assuming all users in the database belong to a shared global namespace, the remediation inspects `TenantMembership` bindings in `apps.platform.identity`.
   - The query:
     ```python
     user_tenants = TenantMembership.objects.filter(
         user=user, is_active=True
     ).values_list("tenant_id", flat=True)

     is_co_tenant = TenantMembership.objects.filter(
         user_id=target_id, tenant_id__in=user_tenants, is_active=True
     ).exists()
     ```
     ensures that an authenticated user belonging exclusively to Tenant 1 cannot query the feed of a user belonging exclusively to Tenant 2, even if they guess or iterate the target `owner_id`.

2. **Branch Constraints:**
   - Where a tenant utilizes multiple branch locations, the orders QuerySet inherits the tenant's order filter constraints (`order_source__iexact="whatsapp"`).
   - Co-tenancy alone is insufficient: caller must possess staff or editing rights (`erp_can_edit`), preventing entry-level cashiers from viewing supervisor feeds.

