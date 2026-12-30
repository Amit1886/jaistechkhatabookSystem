# STEP 5 ACCOUNTING & STOCK FLOW SPECIFICATION
**Project:** JaisTech ERP / Billentra  
**Module:** Inventory & Accounting Event Boundaries  
**Branch:** `phase2-design-production`  
**Status:** VALIDATED  

---

## 1. Strict Boundary Separation of Events

In enterprise accounting and supply chain governance, premature stock recognition or unverified payable creation causes severe financial misstatements. The system enforces strict event separation:

| Event # | Business Event | Model & Service Responsible | Stock Ledger Impact | General Ledger (GL) Impact |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **Purchase Order Issue** | `ProcurementWorkflowService` / `commerce.Order` | **None** | **None** |
| **2** | **Physical Goods Arrival** | `GoodsReceiptWorkflowService.create_grn` (`DRAFT`) | **None** | **None** |
| **3** | **QA Inspection** | `GoodsReceiptWorkflowService.record_inspection` (`INSPECTED`) | **None** | **None** |
| **4** | **GRN Acceptance** | `GoodsReceiptWorkflowService.accept_grn` (`ACCEPTED`) | **Stock IN (`sync_stock_ledger`)** + `Stock.quantity += accepted_qty` | **ZERO GL Posting** |
| **5** | **Batch Registration** | `ProductBatchService.record_batch_receipt` | **Batch allocated & available** | **None** |
| **6** | **Supplier Invoice Entry** | `procurement.PurchaseInvoice` | **None** | **None** |
| **7** | **Three-Way Matching** | `ThreeWayMatchingService.perform_match` | **None** | **None** |
| **8** | **Exception Resolution** | `ThreeWayMatchingService.resolve_exception` | **None** | **None** |
| **9** | **Authorized Financial Posting** | `ThreeWayMatchingService.approve_and_post_financials` | **None (Already recorded in Event 4)** | **Debit: Purchase Expense / Asset<br>Debit: Input GST<br>Credit: Supplier Accounts Payable** |

---

## 2. Inventory Stock Flow Architecture

When `GoodsReceiptWorkflowService.accept_grn` is invoked:
1. It validates that the GRN status is `INSPECTED` and has non-zero accepted quantities.
2. For each accepted item:
   - Creates or updates `ProductBatch` in the receiving warehouse with `available_quantity = accepted_quantity`.
   - Prepares an authoritative `StockLine(product_id, movement='in', quantity=accepted_qty, date=today, warehouse_id)`.
   - Increments physical `commerce.models.Stock.quantity`.
3. Calls `ledger.services.posting.sync_stock_ledger(...)` with `reference_type="procurement.GoodsReceiptNote"`.
4. Marks `is_stock_posted = True` and sets originating PO status to `fulfilled` or `partial`.
5. **Guarantees zero duplicate stock entries** via transactional locking and idempotency checks.

---

## 3. Financial Accounting Posting Architecture

When `ThreeWayMatchingService.approve_and_post_financials` is invoked:
1. Enforces prerequisite: Match status must be `MATCHED` or have an approved exception (`is_exception_approved = True`).
2. Checks that `is_posted` is false (idempotency guard prevents duplicate postings).
3. Obtains authoritative GL accounts:
   - Purchase Expense Account (`get_or_create_system_account(owner, "PURCHASE")`).
   - Input GST Account (`get_or_create_gst_account(owner, "input")`).
   - Supplier Payable Account (`get_or_create_party_account(owner, supplier)`).
4. Assembles balanced double-entry `GLLine` array:
   $$\sum \text{Debits (Taxable Purchase + Input GST)} = \sum \text{Credits (Supplier Payable)} = \text{Invoice Total}$$
5. Invokes authoritative `ledger.services.posting.sync_gl_transaction(...)` creating a `PURCHASE_INVOICE` voucher.
6. Records `is_posted = True`, links `ledger_transaction_id`, and sets `PurchaseInvoice.status = 'approved'`.
