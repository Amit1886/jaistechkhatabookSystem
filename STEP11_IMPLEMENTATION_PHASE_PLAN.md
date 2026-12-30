# STEP 11 — PHASED IMPLEMENTATION PLAN (REUSE-FIRST, LOW RISK)

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Roadmap Status:** **Phase 11A (`ACCEPTED WITH DOCUMENTED EXCEPTIONS`, 2026-11-28)** | Phases 11B–11E **NOT Started (Awaiting User Approval)**  
**Roadmap Lock:** Preserves Steps 1–10; keeps Steps 12–16 locked; zero Step 11 schema/GL/UI changes executed in Phase 11A.

---

## Phase Overview

Implementation proceeds in **5 small, independently verifiable sub-phases**, ensuring zero breakage to live Step 9 (PO), Step 10 (GRN/Batches), or Ledger (`ledger/services/posting.py`) invariants.

---

### Phase 11A — Tenant Security, Permission Alignment & Inspection API Foundation *(Formal Status: `ACCEPTED WITH DOCUMENTED EXCEPTIONS` — Closed 2026-11-28)*
**Delivered Scope (Verified Passing `264/264`, Exit `0`, Zero DB/Migration/UI Mutations):**
- **Security Hotfixes & Business Context Alignment (`completed`):**
  - Replaced invalid `permissions.PermissionDenied` in [`procurement/automation_api_views.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/procurement/automation_api_views.py) (`PurchaseDraftRetrieveAPI`) with `rest_framework.exceptions.PermissionDenied` and unified `_get_owner(request)` across `automation_api_views.py` and `views_grn_workflow.py`.
  - Fixed P0 unscoped IDOR in `CentralIdentityService.get_document_source_relationships` ([`core/services/identity_service.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/services/identity_service.py) + [`core/views_identity.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/views_identity.py)).
  - Unified authoritative `resolve_business_owner` + RBAC/APGS/ABAC enforcement across [`core/services/business_context.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/services/business_context.py), `Transaction360Service`, `OmniSearchService`, and `clickable_service.py`.
  - Built tenant- & portal-safe Inspection Backend ([`core/services/entity_inspector_service.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/services/entity_inspector_service.py) + [`core/views_inspect.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/views_inspect.py)) mounted at `/api/inspect/{preview,history,detail}/<entity_type>/<entity_id>/` and `/portal/api/inspect/<mode>/<entity_type>/<entity_id>/`.
- **Deferred / Next-Phase Items (Kept Untouched for Explicit Phase 11B Authorization):**
  - Additive Step 11 migrations (`PurchaseInvoice`, `PurchaseItem`, `ThreeWayMatch`, `SupplierPayment`/`ReturnNote` FK extensions) and `approve_purchase_draft` GL path unification remain **NOT Started** cleanly so zero Step 11 database schema or posting mutations occurred in Phase 11A.
- **Documented External Regression Exceptions (`EX-11A-01`, `EX-11A-02`):** Recorded in [`KNOWN_LIMITATIONS_AND_EXTERNAL_DEPENDENCIES.md`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/KNOWN_LIMITATIONS_AND_EXTERNAL_DEPENDENCIES.md) and [`STEP11A_FINAL_ACCEPTANCE_REPORT.md`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/STEP11A_FINAL_ACCEPTANCE_REPORT.md). Full repository suite is NOT green until those separate pre-existing issues are remediated.

---

### Phase 11B — Matching Engine Hardening, Tax/Variance Fix, Global Inspect APIs & SoD Guardrails
**Goal:** Eliminate false matches (`INV-SUPP-TAX-ERR` bug), protect ledger/payables integrity, and deliver tenant-safe Preview/History/Detail inspection APIs.
1. **Fix `ThreeWayMatchingService.perform_match`:**
   - Reconcile **Quantity (cumulative across GRNs & prior bills), Unit Rate (inclusive-aware), GST Rate & Tax Amount, Discount, Freight, Round-Off (`<= ₹1`), Missing Items, Unordered Items, and Normalized Duplicate Check**.
   - Store plain-language Hindi/Hinglish mismatch summaries in `MatchDiscrepancy.notes` alongside structured numeric deltas.
2. **Enforce Atomic Locking & Period/Immutability Guards:**
   - Wrap `perform_match`, `resolve_exception`, and `approve_and_post_financials` with `transaction.atomic()` + `select_for_update()`.
   - Enforce Segregation of Duties (`approver != created_by` for sub-users; explicit confirmation audit for sole-owner accounts) + APGS/ABAC checks.
   - Lock `PurchaseInvoice` and `PurchaseItem` financial fields once `is_posted=True`.
3. **Wire GST Sub-Accounts & Complete Balanced Posting:**
   - Post rate-wise Input GST (`get_or_create_gst_account(owner, "input", rate)`), Freight/Charges, Round-Off, and Supplier AP with `abs(ledger_total - invoice.invoice_total) == 0`.
4. **Integrate Debit Note & Supplier Payment Blocking:**
   - Add financial-only vs physical-return Debit Note service reusing `ledger.ReturnNote` + `post_return_note`.
   - Update `AdvancedSupplierPaymentService` to show bill-level balance, knock off advances (`SupplierAdvanceAdjustment`), and block payments against `mismatch_hold` bills.
5. **Global Entity Inspector Backend (`EntityInspectorService` + `Transaction360Service` Extensions):**
   - Implement `/api/inspect/{preview,history,detail}/<entity_type>/<entity_id>/` covering all 24 ERP entity types (`BILLENTRA_GLOBAL_CLICKABLE_RECORDS_HISTORY_POPUP_UX_SPEC.md`) with strict Tenant + RBAC + APGS + ABAC checks, controlled 403/404, paginated timelines, plain Hindi summaries, and Advanced Details toggle for internal PKs.

---

### Phase 11C — Simple Hindi/Hinglish User Flow, Global Dual-Panel Quick Inspect & Traceability UI
**Goal:** Make Step 11 and global record inspection effortless for a non-technical shopkeeper on mobile or desktop without losing page state.
1. **Build Global Hover Preview, Left History Drawer & Center Detail Modal (`base_ui.html` + `universal_clickable_content.js` + `universal_clickable_tags.py`):**
   - Implement debounced (`250ms`) Hover Preview + touch Tap Preview Sheet, `#billentraHistoryDrawer` (Left Panel), and `#billentraDetailModal` (Center Modal with in-modal Back/Forward stack + side-by-side desktop split + state preservation for URL/filters/search/pagination/tabs/scroll/forms).
   - Ensure keyboard trap/Escape handling, focus restoration, ARIA attributes, and reuse of existing `#kpConfirmModal`.
2. **Build Missing Supplier Bill Screens (`procurement/views_step11.py` + `procurement/urls.py`):**
   - `bills/` (`bill_list`): Searchable bills with Traffic-Light badges (`🟢 Sahi`, `🔴 Fark Hai`, `✅ Confirmed`, `💰 Paid`) and clickable supplier/PO/GRN/bill/payment references.
   - `bills/new/` (`bill_create`): 1-Click prefill from PO/GRN **or** Photo/PDF OCR Upload (`InvoiceSource -> PurchaseDraft` side-by-side review) **or** guided non-PO bill entry.
   - `bills/<id>/` (`bill_detail`): Side-by-side Bill Image/PDF viewer + 13-question Traceability Card + Next-Step Action Banner.
3. **Upgrade Matching & Exception Templates:**
   - Redesign `three_way_match_dashboard.html`, `match_detail.html`, `exception_queue.html`, and `posting_history.html` with:
     - Plain Hindi/Hinglish labels & 1-line discrepancy explanations.
     - 3-Column Visual Item Comparison (`Mangaya Tha` vs `Godown Aaya` vs `Bill Mein Likha`).
     - Replace native `confirm(...)` popups with `#kpConfirmModal` structured preview confirmation.
     - Replace all raw PKs (`PO #481`, `Voucher #12`) with clickable human-readable document numbers (`ORD-...`, `GRN-...`, `SH-884`).
     - Responsive `<768px` stacked mobile cards with `44px+` buttons.
4. **Reusable `_procurement_trace_chain.html` Component:**
   - Embed clickable chain across PO Detail, GRN Detail, Bill Detail, Match Detail, and Supplier Payment Detail.

---

### Phase 11D — Navigation, Master Dashboard Integration, WebSocket Cache Sync & Supplier Portal
**Goal:** Make Step 11 and global in-page inspection work cohesively across dashboards, search, real-time updates, and portal.
1. **Sidebar (`core/templatetags/enterprise_navigation.py`):**
   - Add `Supplier Bills (Bill Entry)`, `Hisaab Milao (3-Way Match)`, and `Bill Holds / Exceptions` under `"Suppliers & Vendors"` with APGS visibility checks.
2. **Master Dashboard (`accounts/templates/accounts/dashboard.html`) & Omni-Search (`omni_search_modal.js`):**
   - Extend `#procurement-supplier-master-hub` lifecycle bar cleanly to 11 steps (`9. Supplier Bill -> 10. Hisaab Check -> 11. Khata & Payment`).
   - Add live Step 11 counters (*Unbilled GRNs*, *Blocked Mismatches*, *Ready to Confirm*, *Payable Today*) and make every supplier/PO/GRN/bill/batch cell open the Left History / Center Detail popup cleanly.
   - Subscribe client inspection LRU cache invalidation to existing `universal_realtime_erp.js` WebSocket events (zero extra polling).
3. **Supplier Portal (`portal/views.py`):**
   - Show supplier's submitted `PurchaseInvoice` hold/accepted/paid state and portal-safe quick preview/detail modal strictly scoped by `(portal_user.owner, portal_user.party)`.

---

### Phase 11E — End-to-End Automated Verification & Sign-Off Gate
**Goal:** Execute all 25 test categories from `STEP11_FRONTEND_BACKEND_TEST_PLAN.md` plus two-tenant Playwright desktop/tablet/mobile verification (including Global Hover/Touch, Dual-Panel Navigation, State Preservation, Accessibility, and P0 Regression) before marking Step 11 Complete.
