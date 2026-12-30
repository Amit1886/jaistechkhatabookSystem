# STEP 11B-2 — IMPLEMENTATION DESIGN PLAN (AWAITING STAGE 2 AUTHORIZATION)

**Project:** JaisTech ERP / Billentra  
**Target Subphase:** **Phase 11B-2 — Authoritative GL/Stock Posting Ownership, Calculation-Synced Accounting & Idempotency**  
**Schema Constraint Note:** Additive migrations belong to **`11B-5`** unless explicitly authorized together; therefore the design cleanly separates **code-only 11B-2 protections (usable immediately with zero migrations)** from **schema hardening deferred to 11B-5** (or combined cleanly upon user decision).

---

## 1. Authoritative Ownership Design

### 1.1 Single Source of Truth Boundaries
1. **Physical Stock IN (`PURCHASE`):**
   - **Authoritative Owner:** `GoodsReceiptWorkflowService.accept_grn()` -> `sync_stock_ledger(owner=owner, reference_type="procurement.GoodsReceiptNote", reference_id=grn.id, lines=...)` + `ProductBatchService.record_batch_receipt(...)` + atomic warehouse `commerce.Stock` update (`select_for_update()` / `F()` + decimal-safe rounding) + synced `Product.stock` update.
2. **Purchase Invoice GL (`PURCHASE`):**
   - **Authoritative Owner:** `ThreeWayMatchingService.approve_and_post_financials()` -> `sync_gl_transaction(owner=owner, voucher_type="purchase_invoice", reference_type="procurement.PurchaseInvoice", reference_id=invoice.id, ...)`.
3. **Commerce Signal Isolation (`ledger/services/posting.py:post_invoice`):**
   - When `order.order_type == "PURCHASE"`: check whether `order` is linked to Step 10/11 workflows (`GoodsReceiptNote.objects.filter(purchase_order=order).exists()` or `PurchaseInvoice.objects.filter(order=order).exists()` or `PurchaseDraft.objects.filter(created_order=order).exists()`).
   - If linked: `post_invoice()` MUST **return early without writing GL or StockLedger** (`logger.info("Skipping legacy post_invoice for Step 10/11-governed PO #%s", order.id)`).
   - Legacy standalone direct `commerce.Order(PURCHASE) + commerce.Invoice` flows with **no** GRN, **no** `PurchaseInvoice`, and **no** `PurchaseDraft` keep 100% backward compatibility.
4. **Automation Bridge Alignment (`procurement/automation_engine.py:approve_purchase_draft`):**
   - Stop auto-creating `commerce.Invoice` for Step 10/11-enabled purchase drafts (or mark/route created `PurchaseInvoice` cleanly to `status=PurchaseInvoice.Status.DRAFT` / queued for GRN & 3-Way Match rather than pre-posting GL+Stock via `commerce.Invoice` AND creating a second `PurchaseInvoice(status='posted')`).

---

## 2. GL Entry Breakdown & Calculation Parity (`approve_and_post_financials`)

Align GL journal generation strictly with Phase 11B-1 `step11b1_audit` and `PurchaseInvoice.metadata`:
- **Lines to Construct (`DR == CR` exact):**
  1. `DR PURCHASE`: Purchase taxable net total (net of item & header discounts, verified against `step11b1_audit["totals"]["invoice_subtotal"] - header_discount` or recomputed deterministically with GST-inclusive extraction).
  2. `DR INPUT_GST_<rate>`: Group GST tax **per distinct slab rate** (`get_or_create_gst_account(owner, "input", gst_rate)`) so 5%, 12%, 18%, 28% post to separate `INPUT_GST_5`, `INPUT_GST_12`, `INPUT_GST_18`, `INPUT_GST_28` sub-ledgers!
  3. `DR FREIGHT_INWARD` (or `PURCHASE` sub-account `FREIGHT_INWARD` / `PURCHASE` if no system code — keep `SYSTEM_ACCOUNTS` safe or create/use `FREIGHT_INWARD` EXPENSE account): Freight & approved extra charges (`freight_actual`).
  4. `DR / CR ROUND_OFF` (Expense/Income rounding adjustment): Header `round_off` (`±header_round_off_max`), ensuring `sum(Debits) == sum(Credits) == invoice_total` to the exact paisa (`0.01`)!
  5. `CR PARTY_<supplier.id>`: Exact `invoice_total` payable to Supplier.
- **No Unbalanced Fallback:** Remove the dangerous `if taxable_amount < 0: taxable_amount = total_amount` silently unbalanced fallback; validate exact `DR == CR` before calling `sync_gl_transaction`.
- **Canonical Invoice Status:** Update `PurchaseInvoice.status` to `PurchaseInvoice.Status.POSTED` (`"posted"` — matching existing `PurchaseInvoice.Status` choices without needing schema changes; backward-compatible handling of `"approved"` row #26).

---

## 3. Idempotency, Concurrency & Immutability Safeguards

1. **Canonical Lock Ordering (`transaction.atomic()`):**
   - `perform_match`: Lock `(Order, linked GoodsReceiptNote(s), PurchaseInvoice, existing ThreeWayMatch)`. Reject re-matching if `invoice.status in ("posted", "approved")` or `ThreeWayMatch(supplier_invoice=invoice, is_posted=True).exists()`.
   - `approve_and_post_financials`: Lock `(Order, PurchaseInvoice, GoodsReceiptNote, ThreeWayMatch)` in consistent PK/model order. On SQLite, use an explicit immediate write/meta update or retry-safe guard before evaluating `match.is_posted` so concurrent threads serialize cleanly rather than racing behind no-op `select_for_update()`.
   - Re-check BOTH `match.is_posted` AND `LedgerTransaction.objects.filter(owner=owner, voucher_type=PURCHASE_INVOICE, reference_type="procurement.PurchaseInvoice", reference_id=invoice.id).exists()` to avoid duplicate/overwritten postings if two matches referenced the same invoice.
   - `accept_grn`: Lock `(Order, GoodsReceiptNote, GoodsReceiptItem(s), commerce.Stock(s), Product(s))`; check both `grn.is_stock_posted` and existing `StockLedger(reference_type="procurement.GoodsReceiptNote", reference_id=grn.id)`; update `commerce.Stock` via `F("quantity") + ...` (or locked integer/decimal) and synchronize `Product.stock`.
2. **Idempotent Supplier Advance Posting (`create_supplier_advance` + `gl_post_supplier_payment`):**
   - Rely on a single commit-safe posting path (eliminate redundant synchronous + `on_commit` double-posting rewrite for advances).
3. **Strict Immutability & Delete Guards (No Schema Migration Required First):**
   - Enforce `pre_delete` signals (`procurement/signals.py` or `ledger/signals.py`) blocking `.delete()` (`ProtectedError` / `ValidationError`) on:
     - `PurchaseInvoice` where `status in ("posted", "approved")` or linked `ThreeWayMatch(is_posted=True)` or `LedgerTransaction(reference_type="procurement.PurchaseInvoice", reference_id=instance.id).exists()`
     - `ThreeWayMatch` where `is_posted=True`
     - `GoodsReceiptNote` where `is_stock_posted=True`
     - `PurchaseItem` belonging to a posted `PurchaseInvoice`
   - Enforce `pre_save` / service-level immutability checks rejecting financial field (`invoice_total`, `supplier`, `order`) or line-item edits once posted.
4. **Prevent Silent Failure in Posting Views & Services:**
   - Replace silent `logger.exception` swallowing in UI-invoked posting flows; keep `on_commit` resilient while marking `PurchaseInvoice.status = FAILED` + `error = ...` if an async/automation failure occurs, and sanitize HTTP error messages.
5. **Proposed Implementation Sequence (When Authorized):**
   - **Step A:** Fix `ledger/services/posting.py` (`post_invoice` Step 10/11 guard + `create_supplier_advance` dedup).
   - **Step B:** Harden `procurement/grn_workflow_service.py` (`accept_grn` atomic `Stock`/`Product` sync + SQLite/Postgres lock order + `approve_and_post_financials` multi-rate GST/discount/freight/round-off GL breakdown + `status=POSTED` + cross-check idempotency).
   - **Step C:** Align `procurement/automation_engine.py` (`approve_purchase_draft` stop dual `commerce.Invoice` + `PurchaseInvoice` GL overlap).
   - **Step D:** Add immutability / `pre_delete` guards (`PurchaseInvoice`, `PurchaseItem`, `ThreeWayMatch`, `GoodsReceiptNote`) + read-only management command `audit_procurement_gl_reconciliation` for `TXN 805–810` & `StockLedger 209–216`.
   - **Step E:** Wire clean GL breakdown preview on `match_detail` context & submit double-click lock (preserving UI boundaries), then run full concurrency, double-post, invariant, and Playwright tests!
