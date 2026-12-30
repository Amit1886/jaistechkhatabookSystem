# STEP 11B-2 — SUBPHASE 2: IDEMPOTENCY, ATOMICITY & CONCURRENCY AUDIT

**Project:** JaisTech ERP / Billentra  
**Phase / Task:** Phase 11B-2 Subphase 2 — Read-Only Idempotency, Atomicity & Concurrency Audit  
**Repository:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`  
**Git Branch / HEAD:** `phase2-design-production` / `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Primary DB Engine Observed:** `django.db.backends.sqlite3` (`timeout=60`, `PRAGMA journal_mode = delete`)  
**Target Production Engine (`DATABASE_URL`):** PostgreSQL (`conn_max_age=600`, `READ COMMITTED`)

---

## 1. Executive Audit Summary

Subphase 1 cleanly separated GL (`ThreeWayMatchingService.approve_and_post_financials`) and Stock IN (`GoodsReceiptWorkflowService.accept_grn`) ownership and guarded legacy `commerce.Invoice` via `ledger/services/posting.py:post_invoice`. However, a full end-to-end concurrency and database constraint audit reveals critical gaps in **SQLite concurrency serialization**, **unlocked multi-table mutations**, **missing DB uniqueness constraints on source documents and idempotency keys**, **silent `on_commit` failure swallowing**, **partial-posting exposure on dual `sync_gl_transaction` + `sync_stock_ledger` paths**, and **a GL voucher overwrite bug in `record_advance_refund`**.

---

## 2. File-by-File Findings (Verified Exact Paths & Lines)

### 2.1 `procurement/grn_workflow_service.py`
- **`ProductBatchService.record_batch_receipt` (`L46–133`):**
  - Uses `with transaction.atomic():` (`L80`) and `ProductBatch.objects.select_for_update().filter(owner=owner, product=product, batch_number=batch_number, warehouse=warehouse).first()` (`L81–86`).
  - If an existing batch is matched, it cumulatively adds `received_quantity`, `accepted_quantity`, `rejected_quantity`, and `available_quantity` (`L89–92`); calling it directly twice on the same batch would double-increment stock.
  - On new batch creation (`L105–131`), concurrent calls on SQLite (or Postgres `READ COMMITTED` when row doesn't exist yet) both see `None` and race on `UniqueConstraint(fields=["owner", "product", "batch_number", "warehouse"], name="unique_owner_product_batch_warehouse")`. Also `batch_code` collision fallback (`L111–113`) uses non-locked `.exists()`.
- **`GoodsReceiptWorkflowService.create_grn` (`L190–316`):**
  - Wraps in `transaction.atomic()` (`L208`) and calls `Order.objects.select_for_update()` (`L209–213`) before summing prior GRNs (`L237–241`) to block over-receipt (`L250–254`).
  - On SQLite, `select_for_update()` is a no-op; two parallel `create_grn` calls read the same `prev_sum` and can both create GRNs exceeding ordered quantity.
- **`GoodsReceiptWorkflowService.record_inspection` (`L319–395`):**
  - Blocks `[ACCEPTED, REJECTED]` at `L337–338`, **but does NOT block `PARTIALLY_ACCEPTED` or `grn.is_stock_posted=True`**, allowing post-posting inspection mutation of partially accepted GRNs.
- **`GoodsReceiptWorkflowService.accept_grn` (`L398–534`):**
  - Wraps in `transaction.atomic()` (`L413`) and locks only `GoodsReceiptNote` (`L414–418`). Does **not** lock `Order` (`po.status` updated at `L515–532`), does **not** lock `commerce.Stock`, and does **not** update `commerce.Product.stock`.
  - **Flag-only idempotency (`L428–430`):** Checks `if grn.is_stock_posted: return grn` without verifying `StockLedger` existence (`reference_type="procurement.GoodsReceiptNote", reference_id=grn.id`).
  - **`commerce.Stock` lost-update bug (`L484–490`):** Performs unlocked Python read-modify-write (`stock_obj.quantity = int(Decimal(str(stock_obj.quantity)) + acc_qty); stock_obj.save()`), truncating decimals and losing concurrent increments.
- **`ThreeWayMatchingService.perform_match` (`L840–1678`):**
  - Wraps in `transaction.atomic()` (`L854`), but calls **ZERO `select_for_update()` locks** on `Order` (`L855–859`), `PurchaseInvoice` (`L865–869`), `GoodsReceiptNote` (`L898`), or `ThreeWayMatch` (`L915–918`).
  - Two concurrent `perform_match()` requests on a new `PurchaseInvoice` both evaluate `existing_match = None` (`L915–918`) and create **two `ThreeWayMatch` rows** for one invoice (no DB unique constraint on `ThreeWayMatch.supplier_invoice`).
- **`ThreeWayMatchingService.approve_and_post_financials` (`L1831–1949`):**
  - Locks **only** `ThreeWayMatch` (`L1848–1852`), not `PurchaseInvoice` or `Order`.
  - Checks `if match.is_posted: return match` (`L1856–1858`) without cross-checking `LedgerTransaction` or sibling `ThreeWayMatch` rows for `invoice.id`.
  - Sets `invoice.status = "approved"` (`L1946`) even though `PurchaseInvoice.Status` defines `draft`, `duplicate`, `posted`, `failed` (`procurement/models.py:653–657`).

### 2.2 `ledger/services/posting.py`, `ledger/signals.py`, `ledger/models.py`
- **Database Constraints Present (`ledger/models.py`):**
  - `LedgerAccount`: `uniq_gl_account_owner_code`, `uniq_gl_account_owner_party`.
  - `LedgerTransaction`: `uniq_gl_txn_owner_source` `(owner, voucher_type, reference_type, reference_id)` + `gl_txn_totals_non_negative` + `gl_txn_totals_balanced`.
  - `LedgerEntry`: `uniq_gl_entry_txn_line` + non-negative/one-side `CheckConstraint`s.
  - `Receipt`: `uniq_receipt_owner_source`.
  - `StockLedger`: `uniq_stock_ledger_ref_line_product` `(owner, reference_type, reference_id, reference_line_id, product, movement)` + movement/quantity `CheckConstraint`s. **Gap:** `reference_line_id` is nullable (`L317`), and SQL treats `NULL` rows as distinct in unique indexes unless normalized or conditionally constrained.
  - `StockTransfer`, `JournalVoucher`, `ReturnNote`: **Zero unique/check constraints**.
- **`sync_gl_transaction` (`L229–323`) & `sync_stock_ledger` (`L350–380`):**
  - Each uses its own `with transaction.atomic():` and performs unconditional delete-and-recreate (`LedgerEntry.delete()+bulk_create`, `StockLedger.delete()+bulk_create`) without locking the source document row.
- **No Outer `atomic()` in Legacy Dual Writers:**
  - `post_invoice` (`L502–575`, for legacy standalone `PURCHASE` & `SALE`) and `post_return_note` (`L1095–1128`) run `sync_gl_transaction` and `sync_stock_ledger` in **separate transactions**. If `sync_stock_ledger` fails after `sync_gl_transaction` commits, GL remains posted while `StockLedger` is missing/stale.
- **`schedule_on_commit` (`L1135–1151`) & `ledger/signals.py`:**
  - Executes GL/Stock posting in-process after commit (`transaction.on_commit`), catching all exceptions and only calling `logger.exception(...)` (`L1141–1146`). No retry queue or failure status propagation exists.
  - Zero `pre_delete` or `post_delete` receivers protect posted `PurchaseInvoice`, `ThreeWayMatch`, or `GoodsReceiptNote` (`procurement/signals.py` does not exist).

### 2.3 `procurement/automation_engine.py` & `procurement/automation_api_views.py`
- `approve_purchase_draft` (`L543–697`): Uses `@transaction.atomic` + `PurchaseDraft.objects.select_for_update()` (`L552`), **but** does not validate `locked.status` (`REJECTED`/`FAILED` drafts with `created_order_id=None` could be approved), and on SQLite concurrent calls can both read `created_order_id=None` and create duplicate `Order` + `PurchaseInvoice` records (no unique constraint on `PurchaseDraft.created_order` or `PurchaseInvoice.draft`).
- `process_purchase_draft` (`L411–523`): Not atomic and swallows auto-approve exceptions (`L521–522`).
- `automation_api_views.py` ingestion/webhook APIs (`L120–413`) have no `idempotency_key` / `external_id` uniqueness, so HTTP retries spawn duplicate `InvoiceSource` → `PurchaseDraft` → `Order` → `PurchaseInvoice` chains.

### 2.4 `khataapp/services/advanced_supplier_payment_service.py` & `khataapp/models.py`
- **`khataapp/models.py` Constraints:** `SupplierPayment` (`L707–782`) has **no `Meta` constraints at all** (`idempotency_key` at `L772` is only `db_index=True`, not unique; no `advance_balance >= 0` check). `SupplierAdvanceAdjustment` (`L817`) and `SupplierAdvanceRefund` (`L887`) also have non-unique `idempotency_key` fields.
- **`approve_supplier_payment` (`L479–493`) & `reverse_supplier_payment` (`L352–384`):** Do **NOT** lock `SupplierPayment` via `select_for_update()`. Concurrent `approve_supplier_payment` calls can double-deduct `order.due_amount`.
- **Shadowed Duplicate Methods:** `mark_cheque_cleared` (`L259, L497, L593`) and `mark_cheque_bounced` (`L290, L528, L624`) are each defined **3 times** in the same class, unlocked.
- **`create_supplier_advance` (`L923–1008`):** Uniqueness of `idempotency_key` is only checked via unlocked `.filter().first()` (`L960–969`), AND it calls `post_supplier_payment(advance.id)` inside `atomic()` while `SupplierPayment.save()` schedules `gl_post_supplier_payment` `on_commit` (`ledger/signals.py:116`), writing `LedgerEntry` twice.
- **CRITICAL BUG — `record_advance_refund` (`L1276–1285`):** Calls `sync_gl_transaction(..., voucher_type=RECEIPT, reference_type="khataapp.SupplierPaymentRefund", reference_id=locked_advance.id, ...)` using **`locked_advance.id` instead of `refund_record.id`**. A second partial refund on the same advance **overwrites the first refund's GL voucher**!

### 2.5 `procurement/views_grn_workflow.py` & UI Forms
- `grn_accept` (`L263–297`) & `post_match_financials` (`L568–600`) include CSRF tokens, PRG redirects, and Subphase 1 JS button-disable locks on `#grnAcceptSubmitBtn` and `#postFinancialsSubmitBtn`.
- Missing server-side per-action nonce/idempotency guard across `#resolveModal`, `grn_create`, `grn_inspection`, and `trigger_three_way_match`. Reading `was_posted` prior to entering the service lock can produce stale UI flash wording under concurrent browser tabs.

---

## 3. Direct Answers to the 9 Required Audit Questions

1. **Can repeated requests create duplicate GL?**
   - *Sequential same-PK retries (`accept_grn`, `approve_and_post_financials`):* Blocked by `uniq_gl_txn_owner_source` and service flags.
   - *Bypass/Race scenarios (YES):* (a) Concurrent `perform_match` creating >1 `ThreeWayMatch` for one invoice; (b) Concurrent/retried automation webhooks (`automation_api_views.py`) or duplicate `PurchaseInvoice` rows (no `(owner, supplier, normalized_invoice_number)` DB constraint -> new PKs = new GL vouchers); (c) Deleted posted `PurchaseInvoice` leaving orphaned GL while recreated bill posts again; (d) Concurrent `create_supplier_advance` with non-unique `idempotency_key`. Conversely, `record_advance_refund` *overwrites* prior refund GL (`reference_id=locked_advance.id`).
2. **Can repeated requests create duplicate StockLedger entries?**
   - *Sequential same-GRN retries:* Blocked by `grn.is_stock_posted` and `uniq_stock_ledger_ref_line_product` (when `reference_line_id` is non-null).
   - *Bypass/Race scenarios (YES):* (a) Concurrent `create_grn` on SQLite exceeding PO qty (`select_for_update()` no-op); (b) Calls passing `reference_line_id=None` bypassing SQL `NULL`-distinct uniqueness; (c) Deleted posted GRN leaving orphaned `StockLedger`; (d) Concurrent `accept_grn` corrupting `commerce.Stock` via non-atomic `int(...)` save.
3. **Can concurrent users approve/post the same invoice or GRN?**
   - **Yes.** On **SQLite**, `.select_for_update()` is a silent no-op, so two requests read `is_posted=False` / `is_stock_posted=False` / `created_order_id=None` simultaneously before hitting `OperationalError: database is locked` or stale-read execution. On **PostgreSQL**, `perform_match` (unlocked), `approve_and_post_financials` (`PurchaseInvoice` unlocked), and `approve_supplier_payment` (`SupplierPayment` unlocked) still have race windows.
4. **What happens when a request times out after database commit?**
   - Atomic commits (`accept_grn`, `approve_and_post_financials`, `approve_purchase_draft`) persist cleanly while the client gets 504/timeout. If the client retries, `accept_grn`/`approve_and_post_financials` return idempotently (unless a sibling `ThreeWayMatch` or missing `idempotency_key` created a second object).
5. **What happens when an async / `on_commit` task fails?**
   - Accounting/stock signals run via in-process `schedule_on_commit()` (not Celery), which catches all exceptions with `logger.exception(...)` after commit — leaving saved invoices/payments/returns **without GL or Stock** and with **zero UI error or retry state**.
6. **Can a partially completed posting remain?**
   - *Within `accept_grn` and `approve_and_post_financials`:* Rolled back atomically by `transaction.atomic()`, though `sync_gl_transaction` fires best-effort realtime events before `match.is_posted=True` saves.
   - *Within `post_invoice` & `post_return_note`:* **Yes** — GL and Stock commit in separate transactions, so Stock failure after GL commit leaves partial ledger state.
7. **Are retries safe?**
   - Only for sequential retries of `accept_grn` / `approve_and_post_financials` and single-document `sync_gl_transaction`. Unsafe for `automation_api_views.py` webhooks, `SupplierPayment` (`process_single_payment`, `create_supplier_advance`, `record_advance_refund`), and direct `ProductBatchService.record_batch_receipt` calls.
8. **Are database constraints needed?**
   - **Yes (critical for `11B-5` migrations):** Unique constraints on `ThreeWayMatch(owner, supplier_invoice)`, `PurchaseInvoice(owner, supplier, normalized_invoice_number)` / `PurchaseInvoice(draft)`, `PurchaseDraft(created_order)`, `InvoiceSource(owner, source_type, external_id)`, `khataapp` `SupplierPayment`/`SupplierAdvanceAdjustment`/`SupplierAdvanceRefund(supplier, idempotency_key)`, non-negative/positive `CheckConstraint`s, and non-null or partial-unique `StockLedger.reference_line_id`.
9. **What is the correct locking strategy for SQLite and PostgreSQL?**
   - Canonical lock order (`Order -> GRN -> PurchaseInvoice -> ThreeWayMatch -> commerce.Stock -> ProductBatch`) via `select_for_update()` for PostgreSQL, paired with **conditional immediate-write claim `UPDATE` + `refresh_from_db()`** when `connection.vendor == "sqlite"` (plus SQLite WAL/`busy_timeout` tuning and `OperationalError` bounded retry).
