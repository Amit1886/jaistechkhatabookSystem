# STEP 11A — TENANT SECURITY & OWNER CONTEXT IMPLEMENTATION REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**HEAD Commit (Pre-Change):** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Phase:** 11A — Tenant Security, Permission Alignment & Inspection API Foundation  
**Mode:** Strict Scope Controlled Backend Security Implementation (Zero UI/Shell/Financial/Inventory Changes)

---

## 1. Executive Summary

Phase 11A established the unified backend security, business-owner resolution, and RBAC/APGS/ABAC enforcement layer required before building the Phase 11C/11D global clickable preview, left history panel, and center detail popup UI.

**Critical Security Bugs Resolved in Existing Codebase During Audit & Implementation:**
1. **Unscoped P0 IDOR in `CentralIdentityService.get_document_source_relationships` (`core/services/identity_service.py`):** Previously ignored the `owner` parameter entirely when fetching `commerce.Invoice`, `commerce.Order`, and `khataapp.Party` records, exposing cross-tenant document graphs via `GET /api/v1/identity/relationships/`. Fixed with fail-closed `resolve_business_owner` scoping + APGS/ABAC permission enforcement in `core/views_identity.py`.
2. **Broken `.owner` Lookup & Sub-User Exclusion (`_get_owner`, `Transaction360Service`, `OmniSearchService`, `automation_api_views.py`):** `accounts.User` resolves sub-users via `user.parent` and active `TenantMembership` (`apps/platform/identity/models.py`), NOT `user.owner`. Filtering directly by `owner=request.user` locked out legitimate team members while `procurement/views_grn_workflow.py:_get_owner` checked a non-existent `.owner` field.
3. **GAP-2 Regression Variant in `PurchaseDraftRetrieveAPI` (`procurement/automation_api_views.py:77`):** Still raised non-existent `permissions.PermissionDenied` (guaranteeing HTTP 500 on cross-tenant access). Replaced with `rest_framework.exceptions.PermissionDenied` and unified business-owner scoping across all four `PurchaseDraft*API` classes.
4. **ABAC Fallback Bypass Prevention (`core/services/business_context.py`):** Ensured explicit APGS `DENY`, legacy `permissions_json` `False`, or any triggered ABAC `DENY` rule immediately blocks inspection across multi-key permission bundles without allowing fallback keys to bypass an active deny policy.
5. **Unbounded Related-Object References (`core/services/transaction_360.py`, `core/services/entity_inspector_service.py`):** Hardened related-object resolution recursively (`_object_belongs_to_owner`, `_safe_ref`) and constrained shared `commerce.Warehouse` inspection to tenants with verified transactional linkage (`StockLedger`, `GoodsReceiptNote`, `Order`, `ProductBatch`, `ProcurementRFQ`).

---

## 2. Authoritative Business Context & Permission Reuse

Created [core/services/business_context.py](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/services/business_context.py) reusing existing authorization primitives without inventing a second permission engine:

- `resolve_business_owner(user)`:
  1. Walks `user.parent` chain safely (cycle-protected, max 5 hops).
  2. Honors explicit `user.owner` overrides if attached.
  3. Resolves non-owner active `TenantMembership` rows (`tenant__status="active"`, `tenant__owner__isnull=False`).
  4. Defaults to standalone authenticated `user` root.
- `resolve_tenant_user_ids(owner)`: Collects all active sub-user IDs under `owner` (`parent=owner` and active `TenantMembership`) for models scoped via `created_by` / `wallet__user` (such as `accounts.Expense`, `commerce.Quotation`, `wallet.WalletTransaction`).
- `authorize_user_permission(user, perm_keys, *, request=None, resource=None, seller_id=None)`:
  - Anonymous/inactive -> `False`.
  - Superuser -> `True` (preserving existing audit inspection policy).
  - Deny-first check across all candidate keys (`saas.utils.apgs.apgs_decision == APGS_DENY`, `legacy_permission_value == False`, and `enterprise_control.abac_service.get_effective_abac_decision(..., resource=resource).final_decision == "deny"`).
  - Sub-users / restricted employee roles (`is_restricted_or_subuser`) must explicitly satisfy `user.has_permission(key)` AND object-level ABAC constraints.
  - Standalone root business owners remain functional without breaking existing shopkeeper accounts unless restricted by APGS deny, legacy deny, or ABAC policy.
- `check_user_can_view_advanced_ids(user)`: Restricts raw database PK metadata (`advanced_details`) strictly to superusers, staff, or explicit `admin_advanced_inspect` APGS+ABAC allow — keeping raw PKs hidden from ordinary non-technical users.
- `build_inspect_cache_key(...)`: Keys cached payloads strictly by `(scope, user_id, owner_id, perm_ver, mode, entity_type, entity_id, page)` and runs **after** live authorization succeeds.

---

## 3. Exact Files Created & Modified in Phase 11A

| Action | File Path | Purpose / Summary of Change |
|---|---|---|
| **Created** | [core/services/business_context.py](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/services/business_context.py) | Central business owner resolution, tenant user-ID set, APGS/RBAC/ABAC evaluator, advanced-ID guard, isolated cache key builder. |
| **Created** | [core/services/entity_inspector_service.py](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/services/entity_inspector_service.py) | Central `EntityInspectorService` (`preview`, `history`, `detail`) covering 27+ entity domains + Portal strict isolation + recursive `_object_belongs_to_owner` checks. |
| **Created** | [core/views_inspect.py](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/views_inspect.py) | Fail-closed JSON endpoints (`401`/`400`/`403`/`404`/`200`) for ERP & Portal inspection without leaking stack traces. |
| **Created** | [core/tests_phase11a_inspect_security.py](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/tests_phase11a_inspect_security.py) | Isolated two-tenant P0 security suite verifying positive/negative isolation across all 27 entity domains, sub-users, `TenantMembership`, APGS, ABAC, Portal, recursive FKs, and cache isolation. |
| **Modified** | [core/services/identity_service.py](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/services/identity_service.py) | Fixed unscoped `Invoice`/`Order`/`Party` lookup inside `get_document_source_relationships`; enforces `resolve_business_owner` and fail-closed empty return when owner missing. |
| **Modified** | [core/views_identity.py](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/views_identity.py) | Added `@require_GET`, APGS/ABAC view authorization (`403`), positive integer validation (`400`), and resolved business owner forwarding (`document_relationship_api`). |
| **Modified** | [core/services/transaction_360.py](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/services/transaction_360.py) | Added `_scoped_owner(user)` across all 10 `_resolve_from_*` handlers plus strict owner checks on related `LedgerTransaction`, `Invoice`, `Payment`, `Expense`, `BankTransaction`, `Order`, `Party`, and `WalletTransaction` lookups. |
| **Modified** | [core/services/clickable_service.py](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/services/clickable_service.py) | Added `_REF_TYPE_PERMS` RBAC/APGS/ABAC enforcement (`403`), positive ID validation (`400`), and generic 404 wording inside `transaction_source_explanation_api`. |
| **Modified** | [core/services/omni_search_service.py](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/services/omni_search_service.py) | Aligned search queries to `resolve_business_owner`, fixed `Product` query to support `owner` + `category__owner`, and gated each search group with `authorize_user_permission`. |
| **Modified** | [procurement/views_grn_workflow.py](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/procurement/views_grn_workflow.py) | Updated `_get_owner(request)` to use `get_owner_from_request(request)` cleanly. |
| **Modified** | [procurement/automation_api_views.py](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/procurement/automation_api_views.py) | Fixed invalid `permissions.PermissionDenied` (replaced with `DRFPermissionDenied`) in `PurchaseDraftRetrieveAPI` and aligned `PurchaseDraft*API` classes to `get_owner_from_request`. |
| **Modified** | [khatapro/urls.py](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/khatapro/urls.py) | Mounted `/api/inspect/preview|history|detail/<entity_type>/<entity_id>/`. |
| **Modified** | [portal/urls.py](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/portal/urls.py) | Mounted `/portal/api/inspect/<mode>/<entity_type>/<entity_id>/`. |

---

## 4. Scope Boundary Verification

- **Frontend / Global UI untouched:** Zero edits to `static/js/universal_clickable_content.js`, `templates/core/base_ui.html`, `accounts/templates/accounts/dashboard.html`, sidebar navigation (`enterprise_navigation.py`), or existing modals/drawers.
- **Database Schema untouched:** `makemigrations --check --dry-run --settings=khatapro.test_settings` returned `No changes detected`.
- **Steps 1–10 & Financial/Inventory Records untouched:** No POs, GRNs, invoices, payments, stock entries, or ledger vouchers were added, edited, or deleted on `db.sqlite3`.
