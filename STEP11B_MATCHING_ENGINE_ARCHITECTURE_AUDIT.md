# STEP 11B — MATCHING ENGINE & PURCHASE-TO-PAY ARCHITECTURE AUDIT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**HEAD Commit:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Stage:** Phase 11B — Stage 1 (Strictly Read-Only Architecture & Accounting Audit)  
**Audit Date:** 2026-11-28

---

## 1. Repository Safety & Runtime Context

- **Repository Root:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`
- **Settings / DB:** `khatapro.settings` -> SQLite (`db.sqlite3`), zero local servers listening on `:8000` / `:8080`.
- **Working Tree:** `1,780` pre-existing dirty/untracked entries preserved cleanly; zero code/migration/DB changes applied.

---

## 2. Authoritative Purchase-to-Pay Data Model & Relationship Graph

### 2.1 Existing Entities Inspected

| Layer | Model (File & Lines) | Role & Authoritative Ownership Column | Key Linkages |
|---|---|---|---|
| **Party** | `khataapp.Party` (`khataapp/models.py:22-144`) | Customer/Supplier master (`party_type="supplier"`, `gst`, `state`, `credit_period`, `opening_balance`) | `owner -> User` |
| **Requisition** | `procurement.PurchaseRequisition` / `PurchaseRequisitionItem` / `RequisitionApprovalStep` / `PurchaseRequisitionOrderLink` (`procurement/models.py:1872-2148`) | Multi-tier internal requisition & PO allocation tracking | `owner -> User`, `requested_by -> User`, `order -> commerce.Order` |
| **Purchase Order** | `commerce.Order` (`order_type="PURCHASE"`) & `commerce.OrderItem` (`commerce/models.py:142-400`) | Commercial PO (`discount_type/value/amount`, `tax_percent/tax_amount`, `bill_sundry`, `due_amount`, `payment_due_date`, `warehouse`) | `owner -> User`, `party -> Party`, items link to `Product`, `warehouse` |
| **GRN & QC** | `procurement.GoodsReceiptNote` & `GoodsReceiptItem` (`procurement/models.py:1127-1253`) | Physical delivery & QC (`ordered_quantity`, `previously_received_quantity`, `received_quantity`, `accepted_quantity`, `rejected_quantity`, `damaged_quantity`, `short_quantity`, `hold_quantity`, `unit_cost`, `is_stock_posted`) | `owner -> User`, `purchase_order -> Order`, `supplier -> Party`, `warehouse -> Warehouse`, `po_item -> OrderItem`, `product -> Product` |
| **Lots / Stock** | `procurement.ProductBatch` (`procurement/models.py:1255-1349`), `commerce.Stock` (`commerce/models.py:87-98`), `commerce.Product` & `procurement.ProductUnit` (`models.py:414-455`), `ledger.StockLedger` (`ledger/models.py:276`) | FEFO lot tracking (`accepted_quantity`, `available_quantity`, `unit_cost`), warehouse stock, unit conversions, immutable stock ledger | `owner -> User`, `grn -> GoodsReceiptNote`, `purchase_order -> Order` |
| **OCR Capture** | `procurement.InvoiceSource`, `PurchaseDraft`, `PurchaseDraftItem` (`procurement/models.py:319-642`) | AR-CSSPS capture & parsing (`OCR`, `WhatsApp`, `Email`, `Portal`, `Voice`, `Excel`, `PDF`, `API`, `Manual`) | `owner -> User`, `supplier -> Party`, `source -> InvoiceSource`, `created_order -> Order` |
| **Supplier Bill** | `procurement.PurchaseInvoice` & `PurchaseItem` (`procurement/models.py:644-740`) | Supplier bill header (`invoice_number`, `invoice_date`, `invoice_total`, `status in {draft, duplicate, posted, failed}`, `metadata`) and items (`product`, `raw_name`, `qty`, `unit`, `rate`, `gst_rate`, `amount`) | `owner -> User`, `supplier -> Party`, `source -> InvoiceSource`, `draft -> PurchaseDraft`, `order -> Order` |
| **3-Way Match** | `procurement.ThreeWayMatch` & `MatchDiscrepancy` (`procurement/models.py:1351-1496`) | PO vs GRN vs Bill reconciliation & posting gate (`status`, `po_total`, `grn_landed_total`, `invoice_total`, variances, `is_exception_approved`, `is_posted`, `ledger_transaction`) | `owner -> User`, **single** `purchase_order`, **single** `goods_receipt_note`, **single** `supplier_invoice`, `supplier -> Party`, `ledger_transaction -> LedgerTransaction` |
| **Payables** | `khataapp.SupplierPayment`, `SupplierAdvanceAdjustment`, `SupplierAdvanceRefund` (`khataapp/models.py:707-902`) | Disbursements, advances (`is_advance=True`, `advance_balance`), advance knock-offs | `supplier__owner` / `owner -> User`, `order -> Order` **(NO `purchase_invoice` FK!)** |
| **General Ledger** | `ledger.LedgerAccount`, `LedgerTransaction`, `LedgerEntry`, `ReturnNote`, `ReturnNoteItem`, `FinancialPeriod` (`ledger/models.py:10-605`) | Double-entry vouchers (`reference_type`, `reference_id`), GST accounts, financial period close locks, Credit/Debit notes | `owner -> User`; `ReturnNote.invoice -> commerce.Invoice` **(NO `purchase_invoice` FK!)** |

### 2.2 End-to-End Flow Topology

```mermaid
flowchart LR
    PR["PurchaseRequisition"] --> PO["commerce.Order (PURCHASE)"]
    PO --> GRN["GoodsReceiptNote -> QC inspect -> accept_grn()"]
    GRN -->|Stock IN + Batches| STK["StockLedger (procurement.GoodsReceiptNote) + ProductBatch + commerce.Stock"]
    OCR["InvoiceSource -> PurchaseDraft"] -->|approve_purchase_draft() BYPASSES 3-Way Match!| CI["commerce.Invoice + Order (status=completed)"]
    CI -->|ledger.signals: gl_post_invoice| GL1["LedgerTransaction (commerce.Invoice) + StockLedger IN (DOUBLE!)"]
    OCR --> PI["procurement.PurchaseInvoice"]
    PO --> TWM["ThreeWayMatchingService.perform_match(po, single_grn, pi)"]
    GRN --> TWM
    PI --> TWM
    TWM -->|status=matched or exception_approved| POST["approve_and_post_financials()"]
    POST --> GL2["LedgerTransaction (procurement.PurchaseInvoice)"]
    PO --> SP["SupplierPayment / SupplierAdvanceAdjustment (NO match gate!)"]
```

---

## 3. Critical Architectural Flaws Found

1. **AR-CSSPS Automation Bypasses Matching & Risks Double Posting (`procurement/automation_engine.py:544-660`):**
   - `approve_purchase_draft` creates a **new** `Order(order_type="PURCHASE", status="completed")`, creates a `commerce.Invoice` (`line 591` -> fires `ledger/signals.py:gl_post_invoice` -> posts `LedgerTransaction(commerce.Invoice)` **AND** `StockLedger(IN)`), and ALSO creates a `PurchaseInvoice(status="posted")` (`line 645`) with **no `ThreeWayMatch`** and **no link to the physical GRN**!
2. **Rigid 1:1:1 Match Model (`ThreeWayMatch` in `procurement/models.py:1377-1394`):**
   - `ThreeWayMatch` accepts only **one** `goods_receipt_note` FK and matches items by `grn.items.filter(product=inv_item.product).first()` (`grn_workflow_service.py:631`).
   - Breaks on multi-truck partial deliveries (2 GRNs -> 1 Bill), split billing (1 GRN -> 2 Bills — currently allows **unbounded overbilling across multiple bills**, proven in `db.sqlite3` where `4` bills totaling `28` units all matched GRN `42` with only `6` accepted units!), duplicate SKUs on a PO, and unlinked `inv_item.product is None` (`AttributeError` crash at line `641`).
3. **Disconnected Downstream Sub-Ledgers:**
   - `SupplierPayment` and `SupplierAdvanceAdjustment` link only to `Order`, never `PurchaseInvoice` or `ThreeWayMatch`. **Ten purchase POs in `db.sqlite3` paid ₹2,50,000 without any posted 3-way match.**
   - `ReturnNote.invoice` points only to `commerce.Invoice`, never `procurement.PurchaseInvoice`, and always forces physical stock deduction on purchase returns (`posting.py:1044`).
4. **Incomplete `PurchaseInvoice` & `PurchaseItem` Schema (`procurement/models.py:644-739`):**
   - Missing `normalized_invoice_number` + tenant uniqueness constraint, missing `payment_status`/`paid_amount`, `subtotal_amount`, `discount_amount`, `tax_amount`, `freight_charges`, `round_off`, `due_date`, `attachment`, `is_gst_inclusive`, `is_direct_non_po`, `created_by`, `approved_by`, `approved_at`, `is_locked`.
   - `PurchaseItem` lacks `po_item`, `grn_item`, `hsn_code`, `discount_amount`, `tax_amount`, `cgst_amount`, `sgst_amount`, `igst_amount`.
   - `approve_and_post_financials` (`line 840`) assigns `invoice.status = "approved"`, which is not a valid choice in `PurchaseInvoice.Status` (`draft, duplicate, posted, failed`).
5. **Conflated `ThreeWayMatchingService` Variance Computation:**
   - `perform_match` checks ONLY `inv_item.qty > matching_grn_item.accepted_quantity` and `abs(inv_item.rate - grn_item.unit_cost) / po_rate > 0.02`.
   - Never checks GST rate/amount, underbilling, missing PO/GRN items, unordered items (beyond skipped loop items if `inv_item.product` exists), duplicate invoices, freight, or discounts — and **never assigns `price_variance`, `quantity_variance`, or `tax_variance` fields on `ThreeWayMatch`** (verified all `0` across all 5 DB rows!).
