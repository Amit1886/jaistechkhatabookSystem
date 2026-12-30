# STEP 11B — SEGREGATION OF DUTIES (SoD) & PERMISSION SECURITY AUDIT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Stage:** Phase 11B — Stage 1 Audit  
**Primary Sources:** `core/services/business_context.py`, `procurement/views_grn_workflow.py`, `procurement/grn_workflow_service.py`, `procurement/automation_api_views.py`, `procurement/views_purchase_orders.py`, `procurement/purchase_requisition_service.py`, `khataapp/views_payables.py`, `khataapp/services/advanced_supplier_payment_service.py`, `ledger/views.py`, `portal/views.py`

---

## 1. Action-by-Action Authorization & SoD Audit Matrix

| Action / Operation | Current Code Entrypoint | Auth / Tenant Scope Check | APGS / RBAC / ABAC Enforced? | SoD (`creator != approver`) Enforced? | Verified Gap |
|---|---|---|---|---|---|
| **Invoice Creation (Manual/OCR API)** | `automation_api_views.py:120,174,236` (`PurchaseCaptureOCR/Json/Voice`) | Uses `owner=request.user` instead of `get_owner_from_request(request)`! (`PurchaseDraftList/Retrieve/Process/Approve` already fixed in Phase 11A). | **NO** (`permissions.IsAuthenticated` only) | N/A (maker step) | Sub-users create drafts under `draft.owner=subuser` instead of business owner; no APGS `purchase_orders_create`/`billing_create` check. |
| **Invoice Editing / Bill UI** | *Does not exist in UI yet* (`procurement/urls.py` has zero bill routes) | — | — | — | Needs APGS create/edit checks + `is_posted` immutability lock. |
| **3-Way Match Execution** | `views_grn_workflow.py:399` (`perform_three_way_match`) | `_get_owner(request)` (Phase 11A) | **NO** (`@login_required` only!) | N/A (execution step) | Missing `@require_POST` and missing `authorize_user_permission(..., ("purchase_orders_edit", "purchase_orders_view", ...))`. |
| **Discrepancy Resolution / Override** | `views_grn_workflow.py:479` -> `ThreeWayMatchingService.resolve_exception` (`line 702`) | `_get_owner(request)` | **NO** (`@login_required` only!) | **NO!** Docstring at `line 712` claims SoD, but code NEVER checks `authorized_by != creator`! | **CRITICAL SoD Gap:** Any logged-in employee/sub-user can raise a bill and approve their own mismatch exception! Also lacks `@require_POST` + ABAC approval limit. |
| **Tolerance Override** | Hardcoded `PRICE_TOLERANCE_PERCENT = 2%` in `grn_workflow_service.py:536` | — | **NO** | **NO** | Only `resolve_exception` overrides variance; no dedicated tolerance permission. |
| **Approval & GL Financial Posting** | `views_grn_workflow.py:506` -> `approve_and_post_financials` (`line 735`) & `PurchaseDraftApproveAPI` (`automation_api_views.py:106`) | `_get_owner(request)` / `get_owner_from_request` | **NO** (`@login_required` / `IsAuthenticated` only!) | **NO** | Any user with session access (even view-only role!) can click/POST `post_match_financials` or `/drafts/<id>/approve/` and post GL vouchers! |
| **GRN QA Inspection & Accept** | `views_grn_workflow.py:207, 263` -> `record_inspection`, `accept_grn` | `_get_owner(request)` | **NO** | **SOFT WARNING ONLY (`line 378`)** — `10` GRNs in `db.sqlite3` had `receiving_employee == inspection_employee`! | Non-owner staff self-inspecting deliveries should be blocked cleanly unless sole-owner account. |
| **Supplier Payment & Checker Approval** | `khataapp/views_payables.py:95-229` & `approve_supplier_payment` (`line 481`) | **BROKEN FOR SUB-USERS (`views_payables.py:42-229` uses `owner=request.user`, NOT `resolve_business_owner`)** | **NO on `payment_entry_view` / `payables_dashboard`**! (`_user_can_advance_action` checks advances only & only `user.parent`, missing `TenantMembership`) | **NO** (`approve_supplier_payment` never checks `checker_user != created_by`) | View-only clerk under owner either gets blocked (`owner=user` sees zero POs) or if given access has no APGS check; duplicate code block in `views_payables.py:565-950` vs `978-1365`. |
| **Supplier Advance Adjustment** | `views_payables.py:815` -> `adjust_supplier_advance` (`line 1012`) | `_resolve_tenant_owner` (`user.parent` only) | Uses `evaluate_page_access(user, "supplier_advances.adjust")` | Checked against `requires_approval` on payment creation | Should migrate to Phase 11A `resolve_business_owner` + `authorize_user_permission` so explicit APGS/ABAC denies cannot be bypassed. |
| **Purchase Return / Debit Note** | `ledger/views.py:378, 397, 496` (`debit_note_list`, `return_note_create`, `return_note_post`) | **BROKEN FOR SUB-USERS (`owner=request.user`)** | Checks only `user_has_feature("billing.debit_notes")` + legacy `erp_can_edit(request.user)` (`accounts/roles.py`, defaults unknown group to `ADMIN`!) | **NO** | `accounts/roles.py:59` returns `Role.ADMIN` for any user with no group! Bypasses APGS/ABAC deny rules on sub-users unless `authorize_user_permission` is used. |
| **Supplier Portal (`portal`)** | `portal/views.py` + `core/views_inspect.py:portal_inspect_api` | Verified isolated (`@portal_login_required`, `(owner, party)`) | Enforces `PortalPermission` | N/A (read-only/acknowledge) | Supplier Portal currently cannot mutate invoices/matches/GL; `supplier_billing_dashboard` needs read-only `PurchaseInvoice` visibility in Phase 11D. |

---

## 2. Specific Architectural Findings to Reuse (Zero Second Permission System)

1. **Authoritative Phase 11A Foundation (`core/services/business_context.py`):**
   - `resolve_business_owner(user)` handles `user.parent`, `TenantMembership`, and standalone owners uniformly.
   - `authorize_user_permission(user, perm_keys, request=request, resource=obj)` already enforces:
     - `is_active` / authentication check,
     - APGS `DENY` -> reject (`deny-wins` precedence across all candidate keys),
     - Legacy `permissions_json == False` -> reject,
     - `get_effective_abac_decision(user, key, resource=obj)` -> `deny` rejects (object-level limits like amount thresholds / branch match / own-record guards!),
     - Restricted/sub-user explicit APGS allow check.
2. **Existing SoD Precedent in Step 8 (`procurement/purchase_requisition_service.py:246`):**
   ```python
   if pr.requested_by_id == user.id and not (user.is_superuser or user.is_staff):
       raise PermissionDenied("Segregation of Duties Violation: ...")
   ```
   **Important Improvement for Step 11 SoD:**
   - **Multi-user tenant rule:** When a business has multiple active authorized users (`resolve_tenant_user_ids(owner)` count `> 1`), the user who **created/submitted the PurchaseInvoice** (`created_by_id == actor.id`) or **resolved an exception** MUST NOT self-approve mismatches or self-post financials (`unless` sole-user shopkeeper tenant where `active_tenant_users == 1` OR explicit audit-logged superuser override). Even when sole-user / superuser override applies, record an explicit `sod_override_flag` + audit justification (`Approval/Audit trail`), never silently!
   - **APGS / ABAC Gate (`authorize_user_permission`) MUST ALWAYS run even for sub-users with `is_staff=True` if governed by ABAC rules**, or strictly adhere to Step 2C-A superuser/staff contract (`user_can` / `authorize_user_permission`).
3. **Permission Keys to Standardize (Reusing `seed_enterprise_control.py` + Granular Keys):**
   - Existing canonical APGS nodes in `seed_enterprise_control.py`: `purchase_orders_view`, `purchase_orders_create`, `purchase_orders_edit`, `purchase_orders_approve`, `inventory_view`, `suppliers_view`, `supplier_advances_view`, `billing_view`, `reports_view`, `orders_approve`.
   - Recommendation: Gate Step 11 actions via `authorize_user_permission` supporting canonical seeded keys alongside granular action keys (e.g. `("purchase_orders_approve", "analytics_approve", "orders_approve")` for mismatch override / GL posting; `("purchase_orders_create", "purchase_orders_edit", "billing_create")` for bill entry) so existing seeded RoleTemplates work out of the box while fine-grained ABAC/APGS rules (`purchase_invoice.total <= 50000`, etc.) evaluate cleanly!
