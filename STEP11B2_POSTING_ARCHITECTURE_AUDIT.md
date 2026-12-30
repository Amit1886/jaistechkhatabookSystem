# STEP 11B-2 — POSTING ARCHITECTURE AUDIT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production` (`b05a93ef8d6acca6162723ca9bbe6fb4961427f2`)  
**Scope:** Phase 11B-2 Stage 1 Read-Only Audit (Zero Code / Schema / DB Mutations)  

---

## 1. Executive Architecture Map

Currently, **two parallel, loosely coordinated purchase accounting & inventory pipelines** exist in the codebase:

```mermaid
flowchart TD
    subgraph PathA ["Path A: Commerce Order + Commerce Invoice (Legacy / AR-CSSPS Auto)"]
        O1["commerce.Order (order_type='PURCHASE')"] -->|"add_invoice() or approve_purchase_draft()"| CI["commerce.Invoice.save()"]
        CI -->|"ledger/signals.py: gl_post_invoice -> schedule_on_commit"| PI_FN["ledger/services/posting.py: post_invoice()"]
        PI_FN -->|"reference_type='commerce.Invoice'"| GL1["sync_gl_transaction(PURCHASE_INVOICE): Dr PURCHASE, Dr INPUT_GST_<rate>, Cr PARTY"]
        PI_FN -->|"reference_type='commerce.Invoice'"| SL1["sync_stock_ledger(IN) -> StockLedger"]
        CI -->|"commerce/signals.py: create_invoice_ledger"| UTIL["ledger/utils.py: add_invoice_to_ledger() (no DB writes)"]
    end

    subgraph PathB ["Path B: Step 10/11 Procurement GRN + Three-Way Match"]
        PO["commerce.Order (PURCHASE)"] --> GRN["GoodsReceiptWorkflowService.accept_grn()"]
        GRN --> PB["ProductBatchService.record_batch_receipt()"]
        GRN --> SL2["sync_stock_ledger(IN, ref='procurement.GoodsReceiptNote')"]
        GRN --> CS["commerce.Stock.quantity += accepted_qty"]
        PO --> TWM["ThreeWayMatchingService.approve_and_post_financials()"]
        TWM -->|"reference_type='procurement.PurchaseInvoice'"| GL2["sync_gl_transaction(PURCHASE_INVOICE): Dr PURCHASE, Dr INPUT_GST, Cr PARTY"]
        TWM --> PI_ST["PurchaseInvoice.status = 'approved' (invalid enum!)"]
    end

    subgraph PathC ["Automation Bridge (Risk Overlap)"]
        AUTO["procurement/automation_engine.py: approve_purchase_draft()"] -->|"Creates BOTH commerce.Invoice AND PurchaseInvoice(status='posted')"| PathA
    end
```

---

## 2. Verified Posting Call Paths

### 2.1 Purchase GL Voucher Creation Paths
1. **Path 1 — `ThreeWayMatchingService.approve_and_post_financials` (`procurement/grn_workflow_service.py:1825-1933`)**
   - **Caller:** `procurement/views_grn_workflow.py:554` (`post_match_financials`).
   - **Action:** Locks `ThreeWayMatch` (`select_for_update()`), verifies `status == MATCHED` or `is_exception_approved`, calls `sync_gl_transaction(...)` with `voucher_type="purchase_invoice"`, `reference_type="procurement.PurchaseInvoice"`, `reference_id=invoice.id`.
   - **Entries:** `DR PURCHASE` (`invoice_total - tax_amount`), `DR INPUT_GST` (generic rate=`None`), `CR PARTY_<supplier.id>` (`invoice_total`).
2. **Path 2 — `post_invoice` (`ledger/services/posting.py:391-545`)**
   - **Caller:** `ledger/signals.py:38` (`gl_post_invoice` `post_save` signal on `commerce.Invoice`, scheduled via `schedule_on_commit`). Also triggered automatically when `procurement/automation_engine.py:591` calls `Invoice.objects.create(order=order, ...)` inside `approve_purchase_draft()`.
   - **Action:** Whenever `order.order_type == "PURCHASE"` and `invoice.status != "cancelled"`, calls `sync_gl_transaction(...)` with `voucher_type="purchase_invoice"`, `reference_type="commerce.Invoice"`, `reference_id=invoice.id` **AND** calls `sync_stock_ledger(IN)`!
   - **Entries:** `DR PURCHASE` (`total_amount - order.tax_amount`), `DR INPUT_GST_<rate>`, `CR PARTY_<party.id>`.
3. **Path 3 — Return / Debit Note Reversal (`ledger/services/posting.py:970-1098`)**
   - **Caller:** `ledger/signals.py:204` (`gl_post_return_note` `post_save` signal on `ledger.ReturnNote`).
   - **Action:** When `ReturnNote.status == "posted"` for a `PURCHASE` `commerce.Invoice`, posts `DEBIT_NOTE` GL reversal (`DR PARTY`, `CR PURCHASE`, `CR INPUT_GST_<rate>`) **and** unconditionally writes `StockLedger(OUT)`. Cannot currently link directly to `procurement.PurchaseInvoice`.
4. **Path 4 — Non-Posting Legacy Hook (`commerce/signals.py:9-13` -> `ledger/utils.py:21-34`)**
   - Calls `add_invoice_to_ledger(instance)` which returns a Python `list[dict]` without touching any database model. Safe no-op for DB writes, though dead legacy noise on every `commerce.Invoice` save.

### 2.2 Physical Stock IN & Valuation Paths
1. **`GoodsReceiptWorkflowService.accept_grn` (`procurement/grn_workflow_service.py:398-528`)**:
   - **Caller:** `procurement/views_grn_workflow.py:263` (`grn_accept`).
   - **Action:** Locks `GoodsReceiptNote`, loops accepted line items -> `ProductBatchService.record_batch_receipt(...)`, updates `commerce.Stock.quantity` via read-modify-write, calls `sync_stock_ledger(movement=IN, reference_type="procurement.GoodsReceiptNote", reference_id=grn.id)`, updates `Order.status` (`partial`/`fulfilled`).
   - **Gap:** Does **not** sync `commerce.Product.stock` (verified in `db.sqlite3`: `Product 149.stock = 10` while `commerce.Stock(warehouse=7, product=149).quantity = 48`!).
2. **`post_invoice` (`ledger/services/posting.py:526-545`)**:
   - Posts `StockLedger(IN)` with `reference_type="commerce.Invoice"`, `reference_id=invoice.id`, `reference_line_id=order_item.id` whenever a `commerce.Invoice` exists on a `PURCHASE` `Order`! Does not create `ProductBatch` or increment `commerce.Stock`.

### 2.3 Supplier Payable Creation Paths
- Created inside `sync_gl_transaction` (`CR PARTY_<party.id>`) by **both** Path 1 (`procurement.PurchaseInvoice`) and Path 2 (`commerce.Invoice`).
- Settled independently via `khataapp.SupplierPayment` (`ledger/signals.py:117` -> `post_supplier_payment`) and `AdvancedSupplierPaymentService` (`khataapp/services/advanced_supplier_payment_service.py`), which currently inspect `Order.due_amount` rather than `ThreeWayMatch.is_posted`.

---

## 3. Unresolved Limitations & Defects Discovered During Trace

1. **Dual GL + Stock Risk Across Automation (`approve_purchase_draft`) and Step 10/11:** `approve_purchase_draft` creates both `commerce.Invoice` (auto-posting `commerce.Invoice` GL + Stock IN via signal) and `PurchaseInvoice(status='posted')`. Creating a GRN and 3-Way Match for that PO results in **2x Stock IN** (`commerce.Invoice` + `GoodsReceiptNote`) and up to **2x Purchase GL** (`commerce.Invoice` + `PurchaseInvoice`).
2. **Broken Tax & Total Math inside `approve_and_post_financials` (`grn_workflow_service.py:1871-1910`):**
   - Ignores per-line GST rate buckets (passes `rate=None` -> generic `INPUT_GST` account).
   - Computes raw `(itm.rate * itm.qty) * (itm.gst_rate / 100)` without `.quantize(Decimal("0.01"))`, ignores `is_gst_inclusive`, ignores item/header discounts, ignores freight/round-off splits.
   - If `tax_amount > total_amount` (or inclusive rounding), `taxable_amount` silently falls back to `total_amount` (`line 1879`), causing `_validate_gl_lines` to fail with `Unbalanced GL lines`!
3. **Invalid Status Written by `approve_and_post_financials` (`line 1930`):** Writes `invoice.status = "approved"`, which is absent from `PurchaseInvoice.Status` (`draft`, `duplicate`, `posted`, `failed`).
4. **No `post_delete` / `pre_delete` Void or Immutability Protection on `PurchaseInvoice`, `ThreeWayMatch`, or `GoodsReceiptNote`:** Confirmed in `db.sqlite3` where `LedgerTransaction 805–810` (`₹36,000`) and `StockLedger 209–216` (`42` units) remain active after source `PurchaseInvoice` and `GoodsReceiptNote` deletion.
