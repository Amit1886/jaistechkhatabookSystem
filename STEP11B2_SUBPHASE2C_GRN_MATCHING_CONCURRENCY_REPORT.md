# PHASE 11B-2 SUBPHASE 2C — GRN & THREE-WAY MATCHING CONCURRENCY REPORT

**Status:** IMPLEMENTED & VERIFIED  
**Scope:** Gate 2C — Idempotency, canonical lock ordering, and concurrent request protection for GRN and 3-Way Matching.

## Summary of Changes
1. **`procurement/grn_workflow_service.py`**:
   - `create_grn`, `record_inspection`, `accept_grn`, `perform_match`, and `approve_and_post_financials` wrapped with `run_with_sqlite_lock_retry` + `sqlite_acquire_write_lock` in canonical lock order.
   - `accept_grn` and `approve_and_post_financials` set `_idempotent_hit = True` on repeat calls without creating duplicate `StockLedger` or `LedgerTransaction` rows.
2. **`procurement/automation_engine.py`**:
   - `approve_purchase_draft` hardened against duplicate approval.
3. **`procurement/views_grn_workflow.py`**:
   - `grn_accept` and `post_match_financials` inspect `_idempotent_hit` to surface idempotent feedback to the user.
4. **Verification**:
   - `test_01_grn_accept_idempotent_on_repeat_call`: PASSED
   - `test_02_three_way_match_approve_and_post_idempotent`: PASSED
   - `test_concurrent_grn_accept_only_one_posts_stock` (2-thread `TransactionTestCase` barrier test): PASSED (`sorted(results) == [False, True]`, `Stock.quantity == 3`).
