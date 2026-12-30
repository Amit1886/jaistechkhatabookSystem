# PHASE 14B-1.6: OWNER AUTHORIZATION & ACCESS CONTROL SPECIFICATION

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1.6 — P1 GAP-01 Live Feed Security Remediation  
**Status:** Enforced  

---

## 1. Owner Resolution Hierarchy

The remediation introduces strict authorization logic determining whose orders may be viewed:

1. **Default Mode (No `owner_id` passed):**
   - The caller implicitly receives their own feed: `owner = request.user`.
   - This matches the primary client polling pattern (`dashboard_order_cards.html`).

2. **Self-Query (`owner_id == request.user.id`):**
   - Verified and granted immediately.

3. **Superuser Override (`request.user.is_superuser`):**
   - Platform superadmins may query any user's feed for operational debugging. If the user does not exist, returns **HTTP 404 Not Found**.

4. **Multi-Tenant Staff / Manager Access:**
   - Evaluated via `TenantMembership`:
     - Checks if caller `user` and target `target_id` share active membership in the same `Tenant`.
     - Checks if caller has staff or editing privileges (`user.is_staff or erp_can_edit(user)`).
     - If both conditions match, access is granted.
     - If not co-tenants or not privileged, returns **HTTP 403 Forbidden** (`{"error": "Unauthorized owner access"}`).

5. **Arbitrary Cross-User Query (Unrelated User):**
   - Rejects immediately with **HTTP 403 Forbidden**.

