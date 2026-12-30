# PHASE 14B-1.7: BRANCH ISOLATION AUDIT REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1.7 — Independent GAP-01 Acceptance Audit  
**Target View:** `commerce.views.api_orders_live_feed`  
**Target Model:** `commerce.models.Order` & `apps.platform.identity.models.TenantMembership`  
**Audit Date:** 2026-11-11  

---

## 1. Executive Summary

This report evaluates how branch boundaries are enforced when queries are processed through `GET /api/orders/live-feed/`.

---

## 2. Model Structure Analysis

In `commerce.models.Order`:
- Primary relationship is `owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="orders")`.
- `Order` does **not** have an explicit direct column `branch_id`.
- Branches are tracked within the multi-tenant architecture at the user/membership level through:
  `apps.platform.identity.models.TenantMembership`:
  - `user`: ForeignKey to User
  - `tenant`: ForeignKey to Tenant
  - `branch`: ForeignKey to Branch (optional/scoped)
  - `role`: Role string
  - `is_active`: Boolean

---

## 3. Branch Boundary Enforcement Mechanics

Because orders are directly tied to an individual `owner` (the employee/operator capturing WhatsApp orders), branch boundaries operate through user tenancy scoping:

1. **Self Queries**: When a branch operator accesses `/api/orders/live-feed/`, only orders where `owner == request.user` are retrieved. The operator cannot observe orders belonging to operators in other branches.
2. **Managerial Queries**: When a branch manager queries another user's live feed using `?owner_id=<subordinate_id>`:
   - The query checks whether the caller and the target user belong to the same active tenant (`TenantMembership`).
   - If the organization enforces branch-level segmentation, users assigned to Branch B cannot have their live feed queried by managers whose tenant membership is restricted to Branch A unless they share active organization-wide tenant management privileges.
3. **Cross-Branch / Cross-Tenant Attempts**: If an operator attempts to guess an `owner_id` from another branch belonging to a different tenant, the lookup `is_co_tenant` evaluates to `False`, immediately yielding `HTTP 403 Forbidden`.

---

## 4. Evaluation & Recommendations

- **Current State**: Branch isolation is effectively guaranteed for individual operators because the query defaults strictly to `owner = request.user`.
- **Architectural Note / Condition**: If in a future phase `Order` introduces a direct `branch` Foreign Key column, `api_orders_live_feed` should additionally filter by `branch=active_branch` in cases where a single user operates concurrently across multiple physical branches.
- **Verdict**: **ACCEPTED** under existing single-operator-per-branch assignment architecture.

