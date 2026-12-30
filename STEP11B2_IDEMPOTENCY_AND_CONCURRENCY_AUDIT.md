# STEP 11B-2 — IDEMPOTENCY & CONCURRENCY AUDIT

**Project:** JaisTech ERP / Billentra  
**Database Engine Observed (`db.sqlite3`):** `django.db.backends.sqlite3` (`timeout=60`, `PRAGMA journal_mode = delete`)  

---

## 1. Concurrency & Locking Verification on Actual Backend (SQLite vs Postgres)

1. **`select_for_update()` Limitations on SQLite (`khatapro/settings.py:438-446`):**
   - `db.sqlite3` runs in `journal_mode=delete` with deferred transactions (`transaction.atomic()` emits `BEGIN` without `IMMEDIATE`).
   - Django's SQLite backend treats `.select_for_update()` as a **no-op**: two parallel threads/workers both enter `transaction.atomic()`, read `match.is_posted == False` or `grn.is_stock_posted == False`, and only conflict when attempting the first SQLite `UPDATE`/`INSERT` — throwing `OperationalError: database is locked` or corrupting non-unique state rather than cleanly serializing!
   - Under PostgreSQL (production target), `select_for_update()` acquires real row locks, **ONLY IF** all competing operations lock in a deterministic canonical order (`Order -> GRN -> PurchaseInvoice -> ThreeWayMatch`). Currently:
     - `accept_grn` locks `GoodsReceiptNote` (`line 415`), does **not** lock `commerce.Stock` (`line 478`).
     - `perform_match` locks `Order`, `GoodsReceiptNote`s, `PurchaseInvoice` (added in 11B-1), and `ThreeWayMatch`, **except** `ThreeWayMatch` lacks a DB `UniqueConstraint` when `ThreeWayMatch` does not yet exist! Two concurrent `perform_match` runs on a brand-new `PurchaseInvoice` both get `existing = None` on SQLite / Read Committed and create **two `ThreeWayMatch` rows** for one `PurchaseInvoice`!
     - `approve_and_post_financials` (`grn_workflow_service.py:1843`) locks **only** `ThreeWayMatch`, failing to lock `PurchaseInvoice` or `Order`. If two `ThreeWayMatch` rows exist for the same `PurchaseInvoice`, both execute `sync_gl_transaction` and overwrite each other or leave one match marked `is_posted=True` over the same `LedgerTransaction`!

2. **`commerce.Stock` Non-Atomic Increment (`grn_workflow_service.py:478-484`):**
   ```python
   stock_obj, _ = Stock.objects.get_or_create(product=item.product, warehouse=grn.warehouse, defaults={"quantity": 0})
   stock_obj.quantity = int(Decimal(str(stock_obj.quantity)) + acc_qty)
   stock_obj.save()
   ```
   - Read-modify-write in Python without `select_for_update()` or `F("quantity") + ...` loses updates under concurrent GRN acceptances or concurrent sales deductions!
   - Fractional accepted quantities (e.g., `2.50 kg`) are silently truncated via `int(...)` on `Stock.quantity` (`IntegerField`) while `StockLedger` records `2.50`.

3. **Flag-Only Idempotency Vulnerability:**
   - `accept_grn` (`line 422`): `if grn.is_stock_posted: return grn` relies solely on a boolean flag; it does not cross-check `StockLedger.objects.filter(owner=owner, reference_type="procurement.GoodsReceiptNote", reference_id=grn.id).exists()`.
   - `approve_and_post_financials` (`line 1850`): `if match.is_posted: return match` does not verify `PurchaseInvoice.is_posted` or whether another `ThreeWayMatch` already posted `LedgerTransaction(reference_type="procurement.PurchaseInvoice", reference_id=invoice.id)`.

---

## 2. Database Unique Constraints & Check Constraints Audit

| Constraint / Table | Existing DB Enforcement | Gap Found |
|---|---|---|
| `LedgerTransaction.uniq_gl_txn_owner_source` (`ledger/models.py:123`) | `Unique(["owner", "voucher_type", "reference_type", "reference_id"])` + balanced debit/credit `CheckConstraint` | Enforces 1 GL voucher **per** `reference_type`. Does **not** prevent 1 voucher via `commerce.Invoice` AND 1 voucher via `procurement.PurchaseInvoice` for the same underlying PO/bill! |
| `StockLedger.uniq_stock_ledger_ref_line_product` (`ledger/models.py:323`) | `Unique(["owner", "reference_type", "reference_id", "reference_line_id", "product", "movement"])` + non-negative/one-side checks | Same split-reference hole: allows BOTH `(commerce.Invoice, order_item.id)` AND `(procurement.GoodsReceiptNote, grn_item.id)` IN movements for one purchase! Note also `NULL` `reference_line_id` values remain non-distinct in SQLite SQL NULL semantics. |
| `ThreeWayMatch` (`procurement/models.py:1448`) | Only `match_code` unique! No uniqueness on `supplier_invoice` | Multiple `ThreeWayMatch` rows can attach to one `PurchaseInvoice` and compete to post GL. |
| `PurchaseInvoice` (`procurement/models.py:701`) | Indexes only — zero unique constraint on `(owner, supplier, invoice_number)` or `is_posted` / `is_locked` flags | Duplicate invoice records can be created/re-created and deleted freely without DB guard. |

---

## 3. Signal, Async & Retry Failure Modes

1. **`schedule_on_commit` Silent Swallowing (`ledger/services/posting.py:1104-1120`):**
   - `_run()` catches all exceptions and only calls `logger.exception(...)`. If `post_invoice` or `post_return_note` fails inside `on_commit` (e.g., closed `FinancialPeriod` or unbalanced amounts), the outer HTTP transaction (`Invoice.save()`) has **already committed**, leaving the source document saved without GL/Stock and with **zero error state visible to the user**.
2. **`gl_post_supplier_payment` + `create_supplier_advance` Redundant Execution:**
   - Explicit posting call plus `post_save` `on_commit` signal runs `sync_gl_transaction` twice (`LedgerEntry.delete()` + `bulk_create()`) for one advance.
3. **Unprotected Background / Auto-Approval Paths (`procurement/automation_api_views.py`):**
   - `PurchaseCaptureOCRUploadAPI`, `PurchaseCaptureJsonAPI`, `SupplierAPIIngestInvoiceAPI`, `PurchaseCaptureVoiceAPI`, and `PurchaseCaptureWhatsAppInvoiceWebhookAPI` all call `process_purchase_draft(draft=draft, auto_mode=True)` synchronously during HTTP POST. Retrying the same webhook/upload without an idempotency key or unique `external_id` guard creates new `InvoiceSource` + `PurchaseDraft` (unless `invoice_number` triggers heuristic warning) and can spawn duplicate `Order` + `commerce.Invoice` + `PurchaseInvoice` chains!
4. **Partial Posting / Orphan Risk:**
   - Inside `ThreeWayMatchingService.approve_and_post_financials`: wrapped in `transaction.atomic()`, so if `sync_gl_transaction` throws, `match.is_posted` rolls back cleanly.
   - However, **deletion** of a posted `PurchaseInvoice` or `GoodsReceiptNote` outside UI guards leaves permanent orphaned `LedgerTransaction` and `StockLedger` rows because `ledger/signals.py` has no `post_delete` handler and `PurchaseInvoice` / `GoodsReceiptNote` lack `pre_delete` locks.
