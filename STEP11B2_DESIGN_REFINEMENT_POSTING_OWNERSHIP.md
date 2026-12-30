# STEP 11B-2 DESIGN REFINEMENT — SINGLE POSTING OWNERSHIP

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production` (`b05a93ef8d6acca6162723ca9bbe6fb4961427f2`)  
**Mode:** Stage 1 Design Refinement ONLY (Zero Code / Zero Schema / Zero DB Writes)  

---

## 1. End-to-End Source-to-Effect Target Architecture

```mermaid
flowchart LR
    subgraph Step10_GRN ["Step 10 Physical Receipt"]
        PO["commerce.Order (PURCHASE)"] -->|"1. GoodsReceiptNote + Items"| QA["record_inspection()"]
        QA -->|"2. GRN Accept"| ACC["GoodsReceiptWorkflowService.accept_grn()"]
        ACC -->|"Sole Stock IN Owner"| SL["StockLedger (IN, ref='procurement.GoodsReceiptNote')"]
        ACC --> PB["ProductBatch (accepted_qty, available_qty)"]
        ACC --> ST["Derived Cache Sync: commerce.Stock + Product.stock"]
        ACC -.->|"ZERO GL Voucher"| ZERO["No LedgerTransaction created here"]
    end

    subgraph Step11_GL ["Step 11 Three-Way Match & Financial Recognition"]
        PI["procurement.PurchaseInvoice + PurchaseItem"] -->|"3. 3-Way Match (11B-1)"| TWM["ThreeWayMatchingService.perform_match()"]
        TWM -->|"4. Matched / Approved Exception"| POST_FIN["ThreeWayMatchingService.approve_and_post_financials()"]
        POST_FIN -->|"Sole Purchase GL Owner"| GL["LedgerTransaction (PURCHASE_INVOICE, ref='procurement.PurchaseInvoice')"]
    end

    subgraph Guards ["Legacy & Automation Safety Bridges"]
        CI["commerce.Invoice.save() -> gl_post_invoice"] -->|"schedule_on_commit"| PI_SIG["ledger/services/posting.py: post_invoice()"]
        PI_SIG -->|"SALE Invoice"| LEG_SALE["Unchanged: GL (SALES_INVOICE) + StockLedger (OUT)"]
        PI_SIG -->|"Standalone PURCHASE (no GRN/PurchaseInvoice/Draft)"| LEG_PUR["Unchanged: GL (PURCHASE_INVOICE) + StockLedger (IN)"]
        PI_SIG -->|"Step 10/11-Linked PURCHASE Order"| SKIP["SAFE SKIP: Log & return (no duplicate GL/Stock)"]
        AUTO["automation_engine.approve_purchase_draft()"] -->|"Routes to Step 11 Queue"| PI
    end
```

---

## 2. Exact Duplicate-Effect Paths Identified & Closed

| # | Duplicate-Effect Path (Current Code) | Mechanism & Root Cause | Target Resolution Design |
|---|---|---|---|
| **D1** | `automation_engine.approve_purchase_draft()` (`procurement/automation_engine.py:591, 636`) + `grn_workflow_service.approve_and_post_financials()` (`procurement/grn_workflow_service.py:1825`) | `approve_purchase_draft()` creates **both** `commerce.Invoice` (`post_save` -> `gl_post_invoice` -> `post_invoice` posts `PURCHASE_INVOICE` GL + `StockLedger(IN)`) **and** `PurchaseInvoice(status="posted")` linked to the same `Order`, enabling a second GRN + 3-Way Match GL/Stock posting (`different reference_type`: `commerce.Invoice` vs `procurement.PurchaseInvoice`). | Route `approve_purchase_draft()` to create `Order` + `PurchaseInvoice(status="draft")` for Step 11 verification (instead of unconditionally spawning auto-GL-posting `commerce.Invoice`). If a `commerce.Invoice` does exist on any Step 10/11 PO, `post_invoice()` skips posting. |
| **D2** | Manual `commerce/views.py:add_invoice` (`line 3356`) on an existing PO that already has GRN / `PurchaseInvoice` | Selecting a `PURCHASE` Order in `/commerce/invoices/add/` creates `commerce.Invoice`, triggering `ledger/signals.py:gl_post_invoice` -> **2nd Purchase GL + 2nd Stock IN**. | Guard inside `post_invoice()` (`ledger/services/posting.py:391`) detects Step 10/11 linkage (`GoodsReceiptNote`, `PurchaseInvoice`, or `PurchaseDraft`) and returns without mutating `LedgerTransaction` or `StockLedger`. |
| **D3** | Legacy `commerce/signals.py:create_invoice_ledger` (`line 9`) -> `ledger/utils.py:add_invoice_to_ledger` (`line 21`) | Fires on every created `commerce.Invoice`; currently returns an unused in-memory `list[dict]`. | Confirm non-posting no-op status; keep untouched or safely retired so zero accidental persistence happens. |
| **D4** | Dual `SupplierPayment` advance trigger (`advanced_supplier_payment_service.py:1006` + `ledger/signals.py:117 gl_post_supplier_payment`) | `create_supplier_advance()` calls `post_supplier_payment(advance.id)` inside `atomic()` while `SupplierPayment.save()` schedules `post_supplier_payment` `on_commit`, running `LedgerEntry.delete()` + `bulk_create()` twice. | Consolidate to single `on_commit` posting via `ledger/signals.py` (`gl_post_supplier_payment`), removing redundant inline calls after verifying tests/transaction visibility. |
| **D5** | Concurrent `perform_match()` / deleted-recreated `PurchaseInvoice` | `ThreeWayMatch` has no unique constraint per `supplier_invoice`; deleted posted `PurchaseInvoice` leaves `TXN 805–810` active while a recreated bill gets a new PK and posts again. | Enforce single active `ThreeWayMatch` per `PurchaseInvoice` + strict `pre_delete` immutability lock + normalized `(owner, supplier, invoice_number)` duplicate guard. |

---

## 3. Legacy `post_invoice()` Recognition Rule (Sales-Safe & Standalone-Safe)

Inside `ledger/services/posting.py:post_invoice(invoice_id)` (after resolving `invoice` and `order`):

```text
if is_purchase:
    # Recognize Step 10 / Step 11 managed Purchase Orders cleanly:
    has_step10_11 = (
        order.goods_receipt_notes.exists()
        or order.purchase_invoice_records.exists()
        or PurchaseDraft.objects.filter(created_order_id=order.id).exists()
    )
    if has_step10_11:
        logger.info("Skipping commerce.Invoice post_invoice for Step 10/11 PO #%s", order.id)
        return
```

### Risk, Alternatives & Tradeoffs
- **Alternative A (Reject `commerce.Invoice` creation in `commerce/views.py:add_invoice` too):** Good UX guard, **cannot replace** the guard inside `post_invoice()`, because programmatic callers (`automation_engine`, signals, admin, scripts) create `Invoice` directly in ORM.
- **Alternative B (Global kill of `post_invoice` for ALL `PURCHASE` orders):** **Rejected** — would break existing standalone Commerce purchase invoices (`Order(PURCHASE) + Invoice`) that do not use Step 10 GRNs or Step 11 `PurchaseInvoice`.
- **Recommended Approach:** Predicate inside `post_invoice()` checks the three actual reverse relations (`goods_receipt_notes`, `purchase_invoice_records`, `PurchaseDraft.created_order`), guaranteeing **zero impact** on `is_sale` invoices (`SALES_INVOICE` + Stock OUT) and **zero impact** on legacy standalone purchases (`commerce.Invoice` without Step 10/11).
