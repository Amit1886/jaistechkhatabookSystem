# STEP 11B-2 — SUBPHASE 1: SINGLE GL / STOCK POSTING OWNERSHIP IMPLEMENTATION REPORT

**Project:** JaisTech ERP / Billentra  
**Phase / Subphase:** Phase 11B-2 — Subphase 1 (Single GL / Stock Posting Ownership)  
**Repository:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`  
**Git Branch:** `phase2-design-production`  
**Git HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Migrations Added:** `0` (`makemigrations --check --dry-run`: `No changes detected`)

---

## 1. Objective & Strict Scope Boundary

This implementation establishes a single authoritative posting owner across procurement inventory and accounting flows without introducing schema migrations or touching historical ledgers:

- **Physical Stock IN Owner:** `GoodsReceiptWorkflowService.accept_grn()` (`reference_type="procurement.GoodsReceiptNote"`) — posts physical warehouse `StockLedger` IN movements and `ProductBatch` lots ONLY; creates **zero** GL vouchers (`LedgerTransaction`).
- **Financial GL Payable Owner:** `ThreeWayMatchingService.approve_and_post_financials()` (`reference_type="procurement.PurchaseInvoice"`) — posts balanced `LedgerTransaction` / `LedgerEntry` payable accounting entries ONLY; creates **zero** duplicate `StockLedger` movements.
- **Legacy Bridge Guard:** `ledger/services/posting.py:post_invoice()` detects Step 10/11-governed purchase orders (linked to owner-scoped `GoodsReceiptNote`, `PurchaseInvoice`, or `PurchaseDraft`) and safely skips duplicate Commerce GL & Stock posting, while preserving standalone legacy Commerce Purchases and all Sales Invoices.
- **Automation Draft Routing:** `procurement/automation_engine.py:approve_purchase_draft()` creates the approved `commerce.Order` and a `procurement.PurchaseInvoice(status="draft")` for Step 11 3-Way Match verification without creating an auto-posting `commerce.Invoice`.

Out-of-scope subphases (Subphases 2–5, Phases 11B-3 through 11B-6, and historical voucher modification) were **not** started.

---

## 2. Modified Files & Ownership Changes

### 2.1 `ledger/services/posting.py`
- In `post_invoice(invoice_id)`:
  - Added cross-tenant owner validation (`order.party.owner_id != owner.id`) logging a warning and aborting safely without posting.
  - For `is_purchase` (`order.order_type == "PURCHASE"`), added owner-scoped Step 10/11 governance check across:
    - `GoodsReceiptNote.objects.filter(owner_id=owner.id, purchase_order_id=order.id).exists()`
    - `PurchaseInvoice.objects.filter(owner_id=owner.id, order_id=order.id).exists()`
    - `PurchaseDraft.objects.filter(owner_id=owner.id, created_order_id=order.id).exists()`
  - When governed by Step 10/11, `post_invoice()` logs an informational skip message and returns without creating `LedgerTransaction` or `StockLedger` entries.
  - Standalone legacy `PURCHASE` orders (with no Step 10/11 link) and all `SALE` invoices retain normal GL + Stock posting.

### 2.2 `procurement/automation_engine.py`
- In `approve_purchase_draft()`:
  - Removed automatic `Invoice.objects.create(order=order, ...)` creation so Step 11 drafts never fire legacy `gl_post_invoice` Stock IN or GL vouchers prematurely.
  - Computes total from `order.total_amount()` (with fallback to `locked.total_amount`) and creates `PurchaseInvoice` in `PurchaseInvoice.Status.DRAFT` alongside child `PurchaseItem` lines, attaching metadata `{"auto_approved": bool(auto_approved), "routing": "step11_purchase_invoice_verification"}`.
  - Records `purchase_invoice_id` and `"invoice_id": None` in `AITrainingLog.payload`.

### 2.3 `procurement/grn_workflow_service.py`
- In `GoodsReceiptWorkflowService.accept_grn()`:
  - Added tenant ownership consistency checks validating `purchase_order.owner_id == owner.id` and `supplier.owner_id == owner.id`, raising `ValidationError` on mismatch.
- In `ThreeWayMatchingService.approve_and_post_financials()`:
  - Added tenant ownership consistency checks for `purchase_order`, `supplier`, and `supplier_invoice`, plus terminal invoice status rejection (`cancelled`, `duplicate`, `rejected`, `failed`).

### 2.4 `procurement/views_grn_workflow.py`
- In `grn_accept(request, grn_id)`:
  - Captures pre-call `was_posted = grn.is_stock_posted`.
  - Reports clear UI feedback distinguishing: newly posted physical stock (no GL yet), idempotent already-posted state (`messages.info`), zero-accepted rejected GRN (`messages.warning` — preventing false stock-posted success toasts), and safe error messages on `ValidationError`/unexpected exception.
- In `post_match_financials(request, match_id)`:
  - Captures pre-call `was_posted = match.is_posted`.
  - Verifies `match.is_posted and match.ledger_transaction_id` before reporting Ledger Voucher creation (`messages.success`), shows `messages.info` on repeat POST, and handles failures cleanly.

### 2.5 `procurement/templates/procurement/grn_detail.html`
- Added page-level `{% if messages %}` Bootstrap alert rendering (`#grnMessages`).
- Added clear Hinglish step-separation banners (`#grnOwnershipNotice`, `#grnStockPostedNotice`, `#grnRejectedNotice`).
- Replaced native `confirm()` with Bootstrap modal `#grnAcceptConfirmModal` (reparented to `document.body`, `z-index: 1060`, `bg-white`) displaying Supplier, Stock IN (`Yes (Accepted Qty)`), and Financial GL (`None (0 — 3-Way Match par hoga)`), plus `#grnAcceptSubmitBtn` single-click submit lock with spinner.

### 2.6 `procurement/templates/procurement/match_detail.html`
- Added Hinglish ownership notices (`#matchOwnershipNotice` prior to GL posting, `#matchFinancialPostedCard` post-approval card).
- Replaced native `confirm()` with Bootstrap modal `#postFinancialsModal` (reparented to `document.body`, `z-index: 1060`, `bg-white`) displaying Supplier, Bill/GRN numbers, Payable Total, Physical Stock Effect (`None (0 — Already posted via GRN)`), and Financial GL Effect (`1 Authoritative GL Voucher`), plus `#postFinancialsSubmitBtn` single-click submit lock with spinner.

### 2.7 `procurement/tests_step11b2_subphase1_ownership.py`
- Added 12 comprehensive unit, integration, cross-tenant, and view-level tests verifying all Subphase 1 ownership contracts and non-mutation invariants.
