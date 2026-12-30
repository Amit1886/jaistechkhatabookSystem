# STEP 11B-2 — GL & STOCK OWNERSHIP GAP MATRIX

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production` (`b05a93ef8d6acca6162723ca9bbe6fb4961427f2`)  

---

## 1. Current vs Target Authoritative Ownership Matrix

| Operation | Current Owners (Observed) | Conflict / Overlap Risk | Proposed Authoritative Owner (11B-2) |
|---|---|---|---|
| **Purchase Order Creation** | `commerce/views.py:purchase_order_create`, `automation_engine.approve_purchase_draft` | Clean when manual (`0` GL/stock); **High overlap** when automation auto-creates `commerce.Invoice` + `PurchaseInvoice` together | `commerce.Order` (PO only; zero GL/stock) |
| **Physical Stock IN & Batch Receipt** | 1) `GoodsReceiptWorkflowService.accept_grn` (`ref='procurement.GoodsReceiptNote'`)<br>2) `posting.post_invoice` (`ref='commerce.Invoice'`) | **Dual Stock IN** if both `GRN` and `commerce.Invoice` exist for a PO; `accept_grn` updates `commerce.Stock` + `ProductBatch` + `StockLedger` but leaves `commerce.Product.stock` unsynced | **Sole Step 10/11 Owner:** `GoodsReceiptWorkflowService.accept_grn` (`ref='procurement.GoodsReceiptNote'`). `post_invoice` skips `StockLedger(IN)` for Step 10/11-linked POs |
| **Purchase Invoice GL (Expense + Input GST + Supplier Payable)** | 1) `ThreeWayMatchingService.approve_and_post_financials` (`ref='procurement.PurchaseInvoice'`)<br>2) `posting.post_invoice` via `gl_post_invoice` signal (`ref='commerce.Invoice'`) | Different `reference_type` values bypass `LedgerTransaction.uniq_gl_txn_owner_source`, allowing **2x AP & Purchase vouchers** for one purchase | **Sole Step 10/11 Owner:** `ThreeWayMatchingService.approve_and_post_financials` (`ref='procurement.PurchaseInvoice'`). `post_invoice` only handles standalone legacy Commerce invoices without GRN/`PurchaseInvoice`/`PurchaseDraft` |
| **Input GST Bucket Accounting** | `post_invoice` uses rate-bucketed `INPUT_GST_<rate>`; `approve_and_post_financials` passes `rate=None` -> unbucketed `INPUT_GST` | GST return/GSTR-2B reconciliation mismatch between direct Commerce vs Step 11 bills; inclusive tax double-stripped in `approve_and_post_financials` | Unified rate-bucketed posting (`get_or_create_gst_account(owner, "input", rate)`) honoring Phase 11B-1 `step11b1_audit` lines, discounts, freight & round-off |
| **AR-CSSPS Bill Ingestion (`PurchaseDraft -> PurchaseInvoice`)** | `approve_purchase_draft()` creates `Order(status='completed')` + `commerce.Invoice` (GL+Stock) + `PurchaseInvoice(status='posted')` | Bypasses GRN & 3-Way Match while leaving `PurchaseInvoice` eligible for a second match/post | Feed into `PurchaseInvoice` / GRN / 3-Way Match queue; do **not** emit duplicate GL/Stock via `commerce.Invoice` when Step 11 procurement flow applies |
| **Supplier Payment GL** | `ledger/signals.py:gl_post_supplier_payment` AND explicit call in `create_supplier_advance` (`advanced_supplier_payment_service.py`) | Redundant double GL entry rewrite (`LedgerEntry` delete+recreate) on `create_supplier_advance`; payments lack 3-Way Match hold awareness (`11B-3`) | Single `on_commit` signal path (`ledger/signals.py`), with `11B-3` payment hold check before disbursement |
| **Purchase Returns / Debit Notes** | `ledger/services/posting.py:post_return_note` (`ref='ledger.ReturnNote'`) | Only accepts `commerce.Invoice`; always writes `StockLedger(OUT)` even for price/GST-only adjustments | Support `PurchaseInvoice` link + `adjust_stock` flag (`11B-3`) |

---

## 2. Missing Ownership & Model-Level Guards

| Target Model / Table | Missing Protection | Observed Evidence |
|---|---|---|
| `procurement.PurchaseInvoice` (`purchase_invoices`) | No `is_posted` / `is_locked` guard; no `post_delete` GL void or `pre_delete` lock | Rows `2, 5, 10, 14, 18, 22` deleted from `purchase_invoices` leaving `LedgerTransaction 805–810` (`₹36,000`) orphaned |
| `procurement.GoodsReceiptNote` (`procurement_goods_receipt_notes`) | No `pre_delete` protection once `is_stock_posted=True`; no `post_delete` stock reversal/block | GRNs `6, 12, 15, 26, 30, 34, 38` deleted leaving `StockLedger 209–216` (`42` units) orphaned |
| `procurement.ThreeWayMatch` (`procurement_three_way_matches`) | No `UniqueConstraint` preventing two active matches for one `supplier_invoice`; `ledger_transaction` uses `on_delete=SET_NULL` | Concurrent `perform_match()` calls can race on the same `PurchaseInvoice` |
| `procurement.PurchaseItem` (`purchase_items`) | Editable/deletable even after `PurchaseInvoice` is posted to GL (`status='approved'/'posted'`) | Post-posting line edits silently diverge from `LedgerTransaction` |
