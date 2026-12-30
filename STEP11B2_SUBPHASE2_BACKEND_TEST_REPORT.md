# PHASE 11B-2 SUBPHASE 2 — BACKEND TEST REPORT

**Test Database:** Isolated SQLite (`BILLENTRA_TEST_RUN_ID=phase11b1`, `C:\Users\hp\AppData\Local\Temp\billentra-isolated-tests\django-test-phase11b1.sqlite3`)  
**Settings:** `khatapro.test_settings`

## 1. Subphase 2 Idempotency & Concurrency Suite
Command:
```powershell
$env:BILLENTRA_TEST_RUN_ID="phase11b1"
.venv\Scripts\python.exe manage.py test procurement.tests_step11b2_subphase2_idempotency --settings=khatapro.test_settings --keepdb -v 2
```
Result: **Ran 8 tests in 56.554s — OK**
- `test_01_grn_accept_idempotent_on_repeat_call` — `ok`
- `test_02_three_way_match_approve_and_post_idempotent` — `ok`
- `test_03_post_invoice_atomic_rollback_when_stock_fails` — `ok`
- `test_04_on_commit_failure_records_telemetry` — `ok`
- `test_05_supplier_payment_approve_idempotent_and_single_gl` — `ok`
- `test_06_create_supplier_advance_and_two_partial_refunds_unique_gl` — `ok`
- `test_07_posted_record_immutability_blocks_mutation_and_delete` — `ok`
- `test_concurrent_grn_accept_only_one_posts_stock` — `ok`

## 2. Regression Suites
Command:
```powershell
$env:BILLENTRA_TEST_RUN_ID="phase11b1"
.venv\Scripts\python.exe manage.py test procurement.tests_step11b2_subphase1_ownership procurement.tests_step11b1_matching --settings=khatapro.test_settings --keepdb -v 2
```
Result: **Ran 43 tests in 75.817s — 40 passed, 3 errors**
- `procurement.tests_step11b2_subphase1_ownership`: **12/12 PASSED**
- `procurement.tests_step11b1_matching`: **28/31 PASSED**, 3 errors (`test_05_cumulative_partial_invoices_clean`, `test_06_cumulative_overbilling_across_two_invoices`, `test_23_regression_grn42_and_tax_err_never_false_matched`) — all 3 fail with `ValidationError: Cannot match invoice '...' in 'posted' status.` because Subphase 2 hardening intentionally blocks matching already-`posted` invoices.
