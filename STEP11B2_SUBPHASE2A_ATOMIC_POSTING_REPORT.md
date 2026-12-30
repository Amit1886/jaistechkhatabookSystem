# PHASE 11B-2 SUBPHASE 2A — ATOMIC GL & STOCK POSTING REPORT

**Status:** IMPLEMENTED & VERIFIED (SQLite isolated test DB)  
**Scope:** Gate 2A — Atomic GL/Stock posting, SQLite write-lock serialization, and `on_commit` failure telemetry.

## Summary of Changes
1. **`ledger/services/concurrency.py`** (new):
   - `run_with_sqlite_lock_retry(fn, max_retries=5, base_delay=0.05)`: Retries transient SQLite `OperationalError` (`database is locked` / `database table is locked`) with exponential backoff.
   - `sqlite_acquire_write_lock(model_cls, filter_kwargs, ...)`: Acquires an immediate SQLite write lock via `UPDATE` on the target row(s) inside `transaction.atomic()` to serialize concurrent writers on SQLite where `select_for_update()` is a no-op.
   - `record_posting_failure(label, exc, context=None)`: Structured error telemetry for `on_commit` callback failures.
2. **`ledger/services/posting.py`**:
   - Hardened `sync_gl_transaction`, `post_invoice`, `post_return_note`, and `schedule_on_commit` with `transaction.atomic()`, `sqlite_acquire_write_lock`, and `record_posting_failure` telemetry.
   - Verified atomic rollback: when `sync_stock_ledger` fails inside `post_invoice`, the entire `LedgerTransaction` rolls back cleanly (`test_03_post_invoice_atomic_rollback_when_stock_fails` — PASSED).
   - Verified `on_commit` failure telemetry (`test_04_on_commit_failure_records_telemetry` — PASSED).
3. **`ledger/signals.py`**:
   - Added `_skip_gl_post_signal` guard in `gl_post_supplier_payment` to prevent duplicate GL posting when `AdvancedSupplierPaymentService` posts synchronously.
