# STEP 11B-2 — SUBPHASE 2: ATOMICITY & CONCURRENCY DESIGN

**Project:** JaisTech ERP / Billentra  
**Phase / Target:** Phase 11B-2 Subphase 2 Design (Implementation & Migrations Require Separate Authorization)  
**Scope Alignment:** Separates **Zero-Migration Code Safeguards (`11B-2 Subphase 2`)** from **Schema Constraints (`11B-5`)**

---

## 1. Stable Posting Identities (Target Architecture)

| Workflow Event | Authoritative Target Table | Stable Posting Identity Key | Existing Enforcement | Subphase 2 App Guard + `11B-5` DB Constraint |
|---|---|---|---|---|
| **GRN Physical Stock IN** | `ledger.StockLedger` | `(owner, 'procurement.GoodsReceiptNote', grn.id, grn_item.id, product_id, 'in')` | `uniq_stock_ledger_ref_line_product` | Require non-null `grn_item.id` as `reference_line_id`; cross-check `StockLedger` existence inside lock before mutating `Stock`/`ProductBatch` |
| **Purchase GL Payable** | `ledger.LedgerTransaction` | `(owner, 'purchase_invoice', 'procurement.PurchaseInvoice', pinv.id)` | `uniq_gl_txn_owner_source` | Enforce 1 active `ThreeWayMatch` per `PurchaseInvoice` (`11B-2` app lock + `11B-5` `UniqueConstraint`) + `PurchaseInvoice` normalized `(owner, supplier, invoice_number)` uniqueness |
| **Automation Ingestion** | `procurement.InvoiceSource` / `PurchaseDraft` | `(owner, source_type, external_id)` & `1:1 draft -> order -> pinv` | None | App check in capture APIs + optional `Idempotency-Key` header (`11B-5` partial unique constraint on `external_id` & `created_order`) |
| **Supplier Advance** | `khataapp.SupplierPayment` + `LedgerTransaction` | `(supplier_id, idempotency_key)` -> `('payment', 'khataapp.SupplierPayment', pay.id)` | Index only on `idempotency_key` | Consolidate GL sync solely to `on_commit` (remove inline double-write) + `11B-5` partial `UniqueConstraint` on `idempotency_key` |
| **Supplier Advance Refund** | `khataapp.SupplierAdvanceRefund` + `LedgerTransaction` | `('receipt', 'khataapp.SupplierPaymentRefund', refund.id)` | Currently broken (`locked_advance.id`!) | **Fix `reference_id=refund_record.id`** in `record_advance_refund()` (`11B-5`: unique `(supplier, idempotency_key)`) |

---

## 2. Dual-Engine Locking Strategy (SQLite vs PostgreSQL)

### 2.1 Canonical Lock Ordering (Deadlock Prevention)
Every workflow touching procurement, inventory, or payables MUST acquire locks inside `@transaction.atomic` in strict parent-to-child table order:
1. `commerce.Order` (ordered by `id`)
2. `procurement.GoodsReceiptNote` (ordered by `id`) + `GoodsReceiptItem` (ordered by `id`)
3. `procurement.PurchaseInvoice` (ordered by `id`)
4. `procurement.ThreeWayMatch` (ordered by `id`)
5. `procurement.ProductBatch` (ordered by `id`)
6. `commerce.Stock` (ordered by `product_id`, `warehouse_id`)
7. `khataapp.SupplierPayment` -> `SupplierAdvanceAdjustment` -> `commerce.Order`

### 2.2 PostgreSQL Behavior (`connection.vendor == "postgresql"`)
- Use `.select_for_update()` (with `of=("self",)` where joins exist) following the canonical lock order above.
- Parallel approvals/accepts block cleanly on `READ COMMITTED` row locks until the first writer commits, then re-read committed state (`is_posted=True` / `is_stock_posted=True`) and exit idempotently.

### 2.3 SQLite Serialization Strategy (`connection.vendor == "sqlite"`)
Because SQLite treats `.select_for_update()` as a no-op and uses `DEFERRED` `BEGIN` transactions:
1. **Immediate Atomic Write-Claim Pattern (`11B-2` Code-Only):**
   - Before evaluating posting preconditions in `accept_grn`, `approve_and_post_financials`, `perform_match`, and `approve_purchase_draft`:
     - Execute a conditional atomic claim `UPDATE` **first** inside `transaction.atomic()`:
       - `accept_grn`: `claimed = GoodsReceiptNote.objects.filter(id=grn_id, owner=owner, is_stock_posted=False).update(updated_at=timezone.now())`
       - `approve_and_post_financials`: `claimed = ThreeWayMatch.objects.filter(id=match_id, owner=owner, is_posted=False).update(updated_at=timezone.now())`
       - `approve_purchase_draft`: `claimed = PurchaseDraft.objects.filter(id=draft.id, owner=owner, created_order__isnull=True).update(updated_at=timezone.now())`
     - **Why this works:** The first SQLite `UPDATE` immediately upgrades the SQLite connection to a `RESERVED` write lock, forcing concurrent writers to wait up to `busy_timeout` instead of racing through `SELECT`. Immediately follow with `.refresh_from_db()` inside the transaction and verify `is_posted` / `StockLedger` / `LedgerTransaction` existence!
2. **Bounded Retry Helper (`run_with_sqlite_lock_retry`):**
   - Wrap critical write services with a bounded exponential-backoff retry (e.g., max 3 retries, `0.05s–0.2s` jitter) exclusively on transient `OperationalError("database is locked")` outside/before active DB mutations.
3. **Optional Connection Hook (`connection_created`):**
   - Enable `PRAGMA busy_timeout = 60000;` (and consider `PRAGMA journal_mode = WAL;` where safe with desktop backup workflow) so multi-thread WSGI/ASGI readers do not block writers.

---

## 3. Atomicity, Signals, Timeouts & Partial Failure Recovery Design

1. **Unified Outer `transaction.atomic()` for Legacy Writers (`ledger/services/posting.py`):**
   - Wrap `post_invoice` (`L502–575`) and `post_return_note` (`L1095–1128`) in a single outer `with transaction.atomic():` covering both `sync_gl_transaction` and `sync_stock_ledger` so Stock failure rolls back GL (eliminating partial ledger state).
2. **Move Best-Effort Side Effects Post-Commit:**
   - Ensure realtime WebSocket notifications inside `sync_gl_transaction` (`L304–321`) run via `transaction.on_commit(lambda: publish_tenant_erp_event(...))` rather than mid-transaction inside `approve_and_post_financials`.
3. **`schedule_on_commit` Failure Visibility:**
   - Replace silent swallowing (`L1141–1146`) with structured error recording: when `on_commit` posts an invoice or procurement record fails, persist error telemetry/status (e.g., `PurchaseInvoice.status = FAILED`, `error = str(exc)`) or structured `AITrainingLog` / notification alert so failures never vanish silently.
4. **Supplier Payment & Refund Concurrency Hardening (`khataapp`):**
   - Remove 2 of the 3 duplicate definitions of `mark_cheque_cleared` and `mark_cheque_bounced`.
   - Lock `SupplierPayment` + `Order` with `select_for_update()` (and SQLite conditional claim) inside `approve_supplier_payment`, `reverse_supplier_payment`, `mark_cheque_*`, and `process_single_payment`.
   - Fix `record_advance_refund()` (`L1280`) to pass `reference_id=refund_record.id`.
   - Consolidate `create_supplier_advance` (`L1005–1006`) to rely strictly on `on_commit` `gl_post_supplier_payment` (eliminating double `sync_gl_transaction`).
5. **Re-Match & Re-Inspection Lock Guards (`procurement/grn_workflow_service.py`):**
   - Lock `Order`, `GoodsReceiptNote`s, `PurchaseInvoice`, and `ThreeWayMatch` inside `perform_match()` and reject re-matching if `invoice.status in {"posted", "approved"}` or `ThreeWayMatch(supplier_invoice=invoice, is_posted=True)` exists.
   - Update `record_inspection()` (`L337`) to reject `grn.is_stock_posted` or `PARTIALLY_ACCEPTED`.
   - Standardize `approve_and_post_financials()` invoice status to `PurchaseInvoice.Status.POSTED` (`"posted"`) while remaining backward-compatible with historical `"approved"` rows.

---

## 4. Immutability & Database Constraints Roadmap

### Phase 11B-2 Subphase 2 (Zero Migrations — Signal & Service Layer)
- Create `procurement/signals.py` registered in `ProcurementConfig.ready()` enforcing `pre_delete` and `pre_save` immutability checks:
  - Block `.delete()` (`ProtectedError`/`ValidationError`) on any `GoodsReceiptNote` (`is_stock_posted=True` or linked `StockLedger`), `GoodsReceiptItem` (parent posted), `ThreeWayMatch` (`is_posted=True` or `ledger_transaction_id` set), `PurchaseInvoice` (`status in ("posted", "approved")` or linked GL/posted match), and `PurchaseItem` (parent posted).
  - Block financial edits (`invoice_total`, `supplier`, `order`, item `qty`, `rate`, `gst_rate`, `amount`) on posted `PurchaseInvoice`/`PurchaseItem`; reversals must use `ReturnNote(DEBIT)` or `JournalVoucher`.

### Phase 11B-5 (Schema Migrations — Separate Authorization)
- `ThreeWayMatch`: Add `UniqueConstraint(fields=["owner", "supplier_invoice"], name="uniq_match_owner_pinv")`.
- `PurchaseInvoice`: Add normalized `(owner, supplier, normalized_invoice_number)` unique constraint excluding `duplicate`/`failed`, plus `OneToOneField` or unique constraint on `draft`.
- `PurchaseDraft`: Add `UniqueConstraint(fields=["created_order"], condition=Q(created_order__isnull=False))`.
- `InvoiceSource`: Add partial `UniqueConstraint(fields=["owner", "source_type", "external_id"], condition=~Q(external_id=""))`.
- `khataapp`: Add unique partial constraints on `(supplier, idempotency_key)` and `CheckConstraint`s (`advance_balance >= 0`, `amount > 0`) on `SupplierPayment`, `SupplierAdvanceAdjustment`, `SupplierAdvanceRefund`.
- `ledger.StockLedger`: Disallow null `reference_line_id` or add partial unique constraint for `reference_line_id__isnull=True`.
