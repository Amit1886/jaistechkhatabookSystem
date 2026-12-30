# STEP 11B — GL POSTING, CALL GRAPH & IDEMPOTENCY AUDIT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Stage:** Phase 11B — Stage 1 Audit  
**Primary Sources:** `ledger/signals.py`, `ledger/services/posting.py`, `ledger/utils.py`, `commerce/signals.py`, `procurement/grn_workflow_service.py`, `procurement/automation_engine.py`, `khataapp/services/advanced_supplier_payment_service.py`, `db.sqlite3`

---

## 1. Complete Purchase GL & Stock Posting Call Graph

```mermaid
flowchart TD
    A["GRN Accept: accept_grn()"] -->|"reference_type='procurement.GoodsReceiptNote'"| S1["sync_stock_ledger(IN) + commerce.Stock + ProductBatch"]
    B["3-Way Match Post: approve_and_post_financials()"] -->|"reference_type='procurement.PurchaseInvoice'"| G1["sync_gl_transaction(PURCHASE_INVOICE): Dr PURCHASE, Dr INPUT_GST, Cr PARTY"]
    C["Automation: approve_purchase_draft()"] -->|Creates Order + commerce.Invoice + PurchaseInvoice| C1["commerce.Invoice.save() -> post_save"]
    C1 -->|"ledger/signals.py: gl_post_invoice (on_commit)"| G2["post_invoice(): sync_gl_transaction(PURCHASE_INVOICE, ref='commerce.Invoice') + sync_stock_ledger(IN, ref='commerce.Invoice')"]
    C1 -->|"commerce/signals.py: create_invoice_ledger"| C2["add_invoice_to_ledger() (read-only Python list helper - NO DB WRITE)"]
    D["SupplierPayment.save()"] -->|"ledger/signals.py: gl_post_supplier_payment"| G3["post_supplier_payment(): Dr PARTY, Cr CASH/BANK (ref='khataapp.SupplierPayment')"]
    E["ReturnNote.save()"] -->|"ledger/signals.py: gl_post_return_note"| G4["post_return_note(): sync_gl_transaction(CREDIT/DEBIT_NOTE) + ALWAYS sync_stock_ledger()"]
```

---

## 2. Explicit Verification of the 12 Mandatory Accounting Questions

| # | Audit Question | Verified Answer | Exact Code / DB Evidence |
|---|---|---|---|
| **1** | **Does one purchase create duplicate GL entries?** | **Not on manual Step 10/11 PO flow yet (0 dual-posted orders in `db.sqlite3`), BUT YES if Automation + Step 11 both run OR if `commerce.Invoice` is created on a PO.** | `post_invoice` (`posting.py:518`) posts `reference_type="commerce.Invoice"`, while `approve_and_post_financials` (`grn_workflow_service.py:826`) posts `reference_type="procurement.PurchaseInvoice"`. Different `reference_type`s bypass `sync_gl_transaction`'s uniqueness check (`get_or_create`), creating **two** AP + Purchase + GST vouchers! |
| **2** | **Can both `commerce.Invoice` and `PurchaseInvoice` post the same financial event?** | **YES.** | `automation_engine.approve_purchase_draft` (`lines 591, 636`) creates **both** `commerce.Invoice` (auto-posted by `gl_post_invoice` signal) AND `procurement.PurchaseInvoice` (status `POSTED`), eligible to be matched/posted a second time. |
| **3** | **Are signals and services posting the same event twice?** | **Two Risks Verified:** (a) `commerce/signals.py:12` -> `add_invoice_to_ledger` is a **no-op** (does not write DB), so `commerce.Invoice` itself posts once via `ledger/signals.py:gl_post_invoice`; (b) `create_supplier_advance` (`advanced_supplier_payment_service.py:1006`) calls `post_supplier_payment(advance.id)` explicitly AND `SupplierPayment.save()` also schedules `post_supplier_payment` via `gl_post_supplier_payment` `on_commit`! | For advances, `sync_gl_transaction` keeps it idempotent (replaces same txn's `LedgerEntry` lines), though it writes `LedgerEntry` twice needlessly. For PO + GRN + `commerce.Invoice`, **stock IS posted twice** (`accept_grn` + `post_invoice`)! |
| **4** | **Can retries create duplicate ledger entries?** | **At single-document `sync_gl_transaction` level: NO. Across recreated/deleted `PurchaseInvoice`s: YES — VERIFIED IN `db.sqlite3`!** | `db.sqlite3` contains **`7` `PURCHASE_INVOICE` `LedgerTransaction`s (`id=805..811`, totaling `₹42,000`)** for the **same PO/invoice number `'INV-SUPP-MATCH-01'` (`owner=320`)**: `6` of them (`805..810`, `₹36,000`) reference **deleted `PurchaseInvoice` IDs (`2,5,10,14,18,22`)** that were removed without voiding GL! |
| **5** | **Are posting operations idempotent?** | **`approve_and_post_financials` uses `if match.is_posted: return match`, EXCEPT if `perform_match` is called with two `ThreeWayMatch` records or deleted/recreated `PurchaseInvoice`, OR if `PurchaseDraft` -> `commerce.Invoice` already posted.** | `sync_gl_transaction` (`posting.py:257`) is idempotent *per* `(owner, voucher_type, reference_type, reference_id)`. However `ThreeWayMatch` has no `UniqueConstraint` preventing multiple matches per `PurchaseInvoice` under concurrent `perform_match` calls (since `perform_match` does NOT lock `PurchaseInvoice` with `select_for_update()` before `ThreeWayMatch.objects.filter(...).first()` at line `574`). |
| **6** | **Are transactions atomic?** | **`approve_and_post_financials`, `resolve_exception`, `perform_match`, and `accept_grn` wrap in `transaction.atomic()`.** | `perform_match` (`line 552`) omits `select_for_update()` on `invoice`/`po`/`grn`; `resolve_exception` and `approve_and_post_financials` use `select_for_update()` on `ThreeWayMatch` only (not `PurchaseInvoice`). Also `sync_gl_transaction` fails cleanly inside `with transaction.atomic()`, rolling back `match.is_posted`. |
| **7** | **Can failed matching still post financials?** | **`approve_and_post_financials` blocks if `status != MATCHED and not is_exception_approved` (`line 764`). HOWEVER: `resolve_exception` blindly sets `status = MATCHED`, AND broken matching logic marked `INV-SUPP-TAX-ERR` as `MATCHED` allowing it to post!** | Plus `automation_engine.approve_purchase_draft` posts financials (`commerce.Invoice`) **without running 3-way matching at all**! |
| **8** | **Can rejected invoices post?** | **If `PurchaseInvoice.status == "failed"` / `"duplicate"` / `"rejected"`, `perform_match` (`line 567`) NEVER checks `invoice.status`!** | A user or script can run `perform_match` on a `failed`/`duplicate`/`rejected` `PurchaseInvoice` and proceed to `approve_and_post_financials` if items happen to match GRN! |
| **9** | **Can payment be released while a discrepancy exists?** | **YES — PROVEN BUG IN CODE & `db.sqlite3`!** | `AdvancedSupplierPaymentService.process_single_payment`, `process_multiple_bill_allocation`, and `adjust_supplier_advance` operate exclusively on `Order.due_amount` with **zero check** of `PurchaseInvoice` or `ThreeWayMatch`. **DB Baseline:** `10` POs paid **₹2,50,000** (`khataapp_supplierpayment`) with **0 posted 3-way matches**. |
| **10** | **Can supplier advance adjustment be applied twice?** | **Protected per-PO by `select_for_update()` + `idempotency_key` (`advanced_supplier_payment_service.py:1030-1080`), EXCEPT duplicate view/method definitions & missing `PurchaseInvoice` linkage exist.** | `adjust_supplier_advance` locks `SupplierPayment` and `Order` atomically, verifies `amount <= advance_balance` & `amount <= order.due_amount`, and dedups `idempotency_key`. However `process_single_payment` lacks `idempotency_key`, and `views_payables.py` / `advanced_supplier_payment_service.py` contain duplicated definitions! |
| **11** | **Can a return reverse stock and accounting more than once?** | **Single `ReturnNote` is idempotent via `sync_gl_transaction` + `sync_stock_ledger` (`posting.py:1085-1097`), BUT MULTIPLE `ReturnNote`s can exceed invoiced qty/value AND `post_return_note` ALWAYS deducts stock even for rate/GST-only Debit Notes or rejected-at-GRN items!** | Neither `ReturnNote` creation nor `post_return_note` caps total returned qty/amount across existing `POSTED` notes (`total_returned <= accepted/billed qty`), and `adjust_stock=False` (financial-only Debit Note) is unsupported. |
| **12** | **Is stock valuation consistent with purchase accounting?** | **Discrepancies exist across 3 mechanisms:** (a) `accept_grn` books physical stock qty using PO `unit_cost` at zero GL impact; (b) if `commerce.Invoice` is also created (`PURCHASE`), `post_invoice` posts **duplicate** `StockLedger(IN)` (`posting.py:526-544`); (c) `approve_and_post_financials` posts `PURCHASE` debit = `invoice_total - raw_tax`, which ignores GRN accepted value vs billed freight/variance splits. | StockLedger records qty only (no monetary column), while `ProductBatch.unit_cost` holds PO unit cost; `commerce.Invoice` double-counting and tax/freight commingling break valuation consistency. |

---

## 3. Target Authoritative Purchase Accounting Rule (Phase 11B Design)

1. **Single Physical Stock Path:** `GoodsReceiptWorkflowService.accept_grn()` (`reference_type="procurement.GoodsReceiptNote"`) owns physical stock `IN` (`StockLedger` + `ProductBatch` + `commerce.Stock`).
2. **Single Purchase GL Path (`PURCHASE` Orders / `PurchaseInvoice`):**
   - `ThreeWayMatchingService.approve_and_post_financials()` (`reference_type="procurement.PurchaseInvoice"`) is the **sole** authoritative Purchase GL poster (`Dr PURCHASE`, `Dr INPUT_GST_<rate>` per rate bucket, `Dr FREIGHT_INWARD` / `ROUND_OFF` if applicable, `Cr PARTY_<supplier_id>`).
   - `post_invoice()` in `ledger/services/posting.py` MUST NOT double-post GL or Stock if the `commerce.Order(order_type="PURCHASE")` is linked to Step 10/11 GRN/PurchaseInvoice workflows (and `automation_engine.approve_purchase_draft` must feed into `PurchaseInvoice` + 3-Way Match queue rather than blindly spawning an auto-GL-posting `commerce.Invoice`).
3. **Immutable Posted Records & Deletion Lock:** Once `PurchaseInvoice` / `ThreeWayMatch` is posted (`is_posted=True`), disallow deletion (`PROTECT` / model guard + view block); corrections occur strictly via `ReturnNote(DEBIT)` or reversal in an open `FinancialPeriod`.
