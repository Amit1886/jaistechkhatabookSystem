# PHASE 14A-4: RBAC, ABAC & MULTI-TENANT ISOLATION AUDIT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14A — Complete ERP Discovery & Production Readiness Audit  
**Mode:** Strict Read-Only Audit  

---

## 1. Executive Summary

This audit inspects Billentra's multi-tenant isolation, role-based access control (RBAC), attribute-based access control (ABAC), and branch-level scoping mechanisms across `apps/platform/identity`, `saas`, `core/permissions`, and `core_settings`.

---

## 2. Multi-Tenant Isolation Architecture

### 2.1 Tenant Scoping Model
- **Core Tenant Model:** `apps.platform.identity.models.Tenant`
- **Fields:** `id`, `name`, `slug`, `owner`, `metadata`, `is_active`, `created_at`.
- **Tenant Resolution:** Handled through:
  1. `TenantBootstrapMiddleware` (`saas.middleware.TenantBootstrapMiddleware`): Resolves tenant from request hostname, subdomain, or user context.
  2. Subdomain mapping via `VendorSubdomainMiddleware` (`vendors.middleware.VendorSubdomainMiddleware`).
  3. User association via `UserProfile` and `TenantMembership`.
- **Verification Result:** In Phase 13D-11 tests, Tenant 1 (`tenant-locale-1`) and Tenant 2 (`tenant-locale-2`) demonstrated absolute metadata and preference isolation without cross-tenant bleed.

### 2.2 Potential Cross-Tenant Leakage Risks (Audit Findings)
- **[Finding TENANT-01] Global Model Queries Without Automatic Tenant Manager Scoping**
  - **Location:** Legacy models in `khataapp` and certain `commerce` views.
  - **Risk:** Some legacy views query `Model.objects.filter(user=request.user)` rather than `Model.objects.filter(tenant=request.tenant)`. If multiple users belong to the same tenant organization, they might only see their own records rather than organizational records, or vice-versa if a shared user account is improperly bound.
  - **Classification:** **P2 — Medium Risk**
  - **Recommendation:** Standardize all enterprise models to inherit from a unified `TenantScopedModel` with an enforced `TenantManager` that automatically injects tenant constraints into QuerySets.

---

## 3. RBAC & ABAC Enforcement Engine

### 3.1 Permission Architecture
- **Permission Engine:** `core/permissions/engine.py` & `apps/platform/workforce`
- **Role Hierarchy:**
  1. `SuperAdmin`: Full cross-tenant platform control.
  2. `TenantOwner` / `Admin`: Full control over single tenant organization.
  3. `Manager` / `Accountant`: Access to sales, purchase, reports, and ledger; restricted from company billing and superadmin controls.
  4. `Cashier` / `Staff`: Access restricted to POS terminal (`/pos/`) and basic order entry.
  5. `Customer` / `PortalUser`: Read-only access to customer self-service portal (`/portal/`).

### 3.2 Dynamic Runtime Enforcement
- `PageRuntimeEnforcementMiddleware` (`core.middleware.PageRuntimeEnforcementMiddleware`) intercepts requested URLs and verifies the active user's roles against registered route permissions before dispatching to view handlers.
- **Status:** **Production Ready with High Coverage**.

