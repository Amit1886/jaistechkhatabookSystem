# STEP 11B-2 DESIGN REFINEMENT — ATOMICITY, IDEMPOTENCY & CONCURRENCY

**Project:** JaisTech ERP / Billentra  
**Verified Database Backend (`db.sqlite3`):** `django.db.backends.sqlite3` (`timeout=60`, `PRAGMA journal_mode = delete`)  
**Target Production Backend:** PostgreSQL (`READ COMMITTED` / real `SELECT ... FOR UPDATE` row locks)  

---

## 1. Stable Posting Identities

| Domain Event | Authoritative Table | Stable Posting Identity Key | Existing DB Enforcement | Target Phase 11B-2 / 11B-5 Enforcement |
|---|---|---|---|---|
| **Purchase GL Voucher** | `ledger.LedgerTransaction` | `(owner, voucher_type='purchase_invoice', reference_type='procurement.PurchaseInvoice', reference_id=purchase_invoice.id)` | `uniq_gl_txn_owner_source` (`ledger/models.py:123`) | **Plus** source-side uniqueness: max 1 active `ThreeWayMatch` per `PurchaseInvoice` + normalized duplicate invoice number guard `(owner, supplier, normalized_invoice_number)` |
| **GRN Stock IN** | `ledger.StockLedger` | `(owner, reference_type='procurement.GoodsReceiptNote', reference_id=grn.id, reference_line_id=grn_item.id, product_id, movement='in')` | `uniq_stock_ledger_ref_line_product` (`ledger/models.py:323`) | Enforce `reference_line_id` non-null (`grn_item.id`) on every GRN line + lock GRN header & `Stock` atomically |
| **Idempotency Token (Optional API/Form)** | Request / Metadata / Column | `ThreeWayMatch.id` + `PurchaseInvoice.id` + `idempotency_key` in `PurchaseInvoice.metadata` / `ThreeWayMatch` | None on matching/post views today | Embed hidden per-render/action nonce or `match.id` lock check + cross-check `LedgerTransaction` existence before creating voucher |

---

## 2. Database Engine Behavior: SQLite (Dev/Test) vs PostgreSQL (Production)

> **CRITICAL ARCHITECTURAL FACT:** On SQLite, Django's `.select_for_update()` compiles to **nothing** (a silent no-op). Under SQLite's default `BEGIN` (`DEFERRED` mode with `journal_mode=delete`):
> 1. Concurrent Thread A and Thread B both issue `SELECT ...` and **both read `is_posted=False` simultaneously** (no write lock acquired!).
> 2. When Thread A writes, it upgrades to `RESERVED/EXCLUSIVE` lock; Thread B either raises `sqlite3.OperationalError: database is locked` once `timeout` expires or, if Thread A commits first, Thread B proceeds with stale in-memory state (`is_posted=False`)!
>
> **On PostgreSQL:** `.select_for_update()` acquires real row-level `FOR UPDATE` locks inside `READ COMMITTED`, so Thread B blocks on the `SELECT` until Thread A commits, and then re-reads the committed `is_posted=True` row cleanly!

### Concurrency Serialization Design That Works on BOTH SQLite & PostgreSQL

1. **Canonical Lock Ordering (Avoid Deadlocks on Postgres):**
   Always lock parent-to-child in fixed order inside `@transaction.atomic`:
   `Order` -> `GoodsReceiptNote` (`order_by("id")`) -> `PurchaseInvoice` -> `ThreeWayMatch` -> `commerce.Stock` (`order_by("product_id", "warehouse_id")`).
2. **SQLite Immediate-Write Serialization Pattern:**
   Inside `approve_and_post_financials` and `accept_grn`, when running on `connection.vendor == "sqlite"`:
   - Execute an atomic conditional claim `UPDATE` **before** calling `sync_gl_transaction` / `sync_stock_ledger` (e.g., `claimed = ThreeWayMatch.objects.filter(id=match.id, owner=owner, is_posted=False).update(updated_at=timezone.now())` or claim status/lock marker inside `transaction.atomic()`!). Because SQLite upgrades an `UPDATE` statement immediately to a transaction write lock, any parallel SQLite thread serializes *right on the `UPDATE`* (or cleanly retries on transient `database is locked`) and then re-reads fresh committed DB state (`match.refresh_from_db()` / `invoice.refresh_from_db()`)!
   - **AND** use `LedgerTransaction.objects.filter(owner=owner, voucher_type=PURCHASE_INVOICE, reference_type="procurement.PurchaseInvoice", reference_id=invoice.id).first()` inside the locked section rather than trusting stale boolean flags alone.
3. **Database-Level Unique Constraints (Schema Step `11B-5`, App Guard in `11B-2`):**
   - `11B-2` (code-only): In `perform_match()`, check/update existing `ThreeWayMatch` for `supplier_invoice` deterministically (`order_by("id").first()` inside lock) and clean up or reject any conflicting second match; in `approve_and_post_financials()`, bind `LedgerTransaction` uniquely to `purchase_invoice.id` and check `ThreeWayMatch.objects.filter(supplier_invoice=invoice, is_posted=True).exclude(id=match.id).exists()`.
   - `11B-5` (migrations): Add `OneToOneField` or conditional `UniqueConstraint` on `ThreeWayMatch(supplier_invoice)` and `PurchaseInvoice(owner, supplier, normalized_invoice_number)`.

---

## 3. Transaction Boundaries, Retry Safety & Failure Recovery

| Operation | Exact Atomic Boundary | Failure / Rollback Behavior | Retry Behavior |
|---|---|---|---|
| **`accept_grn`** (`grn_workflow_service.py:398`) | Single `with transaction.atomic():` wrapping `ProductBatchService.record_batch_receipt`, `commerce.Stock` locked `F()` update, `Product.stock` sync, `sync_stock_ledger`, `grn.is_stock_posted=True`, and `Order.status`. | Any validation or DB error rolls back batches, stock cache, StockLedger, GRN flags, and PO status together (`0` partial stock). | If `grn.is_stock_posted` AND `StockLedger(ref='procurement.GoodsReceiptNote', id=grn.id)` both exist -> idempotent return `grn`. If `is_stock_posted=True` yet `StockLedger` missing (corrupted state) -> raise `ValidationError` rather than silently succeeding! |
| **`approve_and_post_financials`** (`grn_workflow_service.py:1825`) | Single `with transaction.atomic():` wrapping `FinancialPeriod` check, GL line calculation & balance verification, `sync_gl_transaction`, `match.is_posted=True`, `match.ledger_transaction=txn`, `invoice.status='posted'`. | Closed period, zero/negative total, missing party account, or DB error rolls back GL entries, match status, and invoice status atomically. | If `match.is_posted` AND `match.ledger_transaction_id` exist -> return `match`. If another `ThreeWayMatch` already posted `invoice.id` -> raise `ValidationError` (`Duplicate posting blocked`). |
| **`post_invoice`** (`ledger/services/posting.py:391`) | Called via `schedule_on_commit`. For Step 10/11 POs, skips immediately (`0` DB writes). | Standalone `commerce.Invoice` failures logged cleanly without silently overwriting Step 11 state. | Safe idempotent overwrite via `sync_gl_transaction` per `commerce.Invoice`. |

---

## 4. Immutable Posted Records Design

**Why Needed (Proven by `TXN 805–810` & `StockLedger 209–216`):** Deleting a posted `PurchaseInvoice`, `PurchaseItem`, `ThreeWayMatch`, or accepted `GoodsReceiptNote` currently succeeds silently in ORM/admin and leaves permanent orphaned GL and StockLedger rows.

**Code-Level Immutability Design (`11B-2`):**
1. **`pre_delete` Receivers (`procurement/signals.py` registered in `ProcurementConfig.ready()`):**
   - Block `.delete()` with `ValidationError` / `ProtectedError` on:
     - `GoodsReceiptNote` if `instance.is_stock_posted` or `StockLedger.objects.filter(reference_type="procurement.GoodsReceiptNote", reference_id=instance.id).exists()`.
     - `GoodsReceiptItem` if parent `grn.is_stock_posted`.
     - `ThreeWayMatch` if `instance.is_posted` or `instance.ledger_transaction_id is not None`.
     - `PurchaseInvoice` if `instance.status in ("posted", "approved")` or `ThreeWayMatch.objects.filter(supplier_invoice=instance, is_posted=True).exists()` or `LedgerTransaction.objects.filter(reference_type="procurement.PurchaseInvoice", reference_id=instance.id).exists()`.
     - `PurchaseItem` if parent `purchase_invoice` is posted/locked.
2. **Post-Posting Mutation Block (`perform_match` + `pre_save`):**
   - `perform_match()` rejects re-matching any `PurchaseInvoice` that is already `posted`/`approved` or linked to a posted `ThreeWayMatch`.
   - `PurchaseInvoice` / `PurchaseItem` `pre_save` rejects edits to `invoice_total`, `supplier`, `order`, `qty`, `rate`, `gst_rate`, `amount` once posted (except updating workflow metadata/error fields explicitly allowed or payment status). Corrections must use `ReturnNote(DEBIT)` or compensating `JournalVoucher`.
