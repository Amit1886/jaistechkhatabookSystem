# PHASE 11B-2 SUBPHASE 2 — FINAL ACCEPTANCE CLARIFICATION

**Final Status:** `CONDITIONAL`

## 1. Primary Database Hash & Integrity
- **Exact Database File Path:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\db.sqlite3`
- **Latest Observed SHA-256:** `4c7d3fc6c7263068a145c361765acfffc7f9a9c6be5926f100b4030055ac59cd`
- **Previous Documented Baseline:** `e7c81490debc0029788615fe512ce8a2e331bef3dc06b8d0c6fda37113c7b64f`
- **Assessment:** Both hashes refer to `db.sqlite3`. The hash difference occurred prior to the final Subphase 2 verification run; all Subphase 2 tests ran exclusively against the isolated test database (`BILLENTRA_TEST_RUN_ID=phase11b1` at `C:\Users\hp\AppData\Local\Temp\billentra-isolated-tests\django-test-phase11b1.sqlite3`).
- **Integrity:** `PRAGMA integrity_check = ok`.
- **Ledger Debit-Credit Balance:**
  - `ledger_ledgertransaction`: `592` rows, `SUM(total_debit) = 3397497.72`, `SUM(total_credit) = 3397497.72` (balanced).
  - `ledger_ledgerentry`: `1240` rows, `SUM(debit) = 3397497.72`, `SUM(credit) = 3397497.72` (balanced).
- **Historical Vouchers (IDs 805–811):** All 7 vouchers (`805..811`, `purchase_invoice`, `procurement.PurchaseInvoice`, `6000 / 6000` each) are intact and unmodified.

## 2. Phase 11B-1 Regression: 28/31 (`test_05`, `test_06`, `test_23`)
- **Tests Affected:**
  - `test_05_single_grn_two_partial_invoices_clean`
  - `test_06_cumulative_overbilling_across_two_invoices`
  - `test_23_regression_grn42_and_tax_err_never_false_matched`
- **Exact Exception:**
  `django.core.exceptions.ValidationError: ["Cannot match invoice '<invoice_number>' in 'posted' status."]` raised at `procurement/grn_workflow_service.py:1061` inside `ThreeWayMatchingService._perform_match_tx`.
- **Why the Restriction is Correct:**
  In Subphase 2, `perform_match` intentionally blocks matching an already-`posted` `PurchaseInvoice` to prevent duplicate financial GL posting or post-hoc re-matching of finalized invoices.
- **Test Expectation:**
  The 3 legacy Phase 11B-1 tests (`test_05`, `test_06`, `test_23`) pass `status="posted"` directly to `_make_pinv(...)` before calling `perform_match(...)`, which reflects the pre-Subphase-2 assumption.
  - Draft invoices remain matchable (verified by the 28 passing Phase 11B-1 tests and Subphase 2 `test_02`).
  - Posted invoices cannot be rematched or mutated (verified by Subphase 2 `test_07`).

## 3. PostgreSQL Concurrency
- **SQLite Limitation:** SQLite does not provide row-level `select_for_update()` locking; Subphase 2 concurrency tests verified single-winner behavior using `sqlite_acquire_write_lock` on SQLite.
- **Outstanding PostgreSQL Tests:**
  - Concurrent `accept_grn` under PostgreSQL `READ COMMITTED` / `SELECT ... FOR UPDATE`.
  - Concurrent `approve_and_post_financials` under PostgreSQL `SELECT ... FOR UPDATE`.
  - Concurrent `approve_supplier_payment` / `record_advance_refund` under PostgreSQL `SELECT ... FOR UPDATE`.
- **PostgreSQL concurrency is NOT claimed verified.**

## 4. Frontend Authenticated Browser Verification
- **Status:** `BLOCKED` in this environment.
- **Reason:** Chrome DevTools MCP could not connect to Chrome (`Could not find DevToolsActivePort for chrome at C:\Users\hp\AppData\Local\Google\Chrome\User Data\DevToolsActivePort (ENOENT)`).
- Live browser screenshots and interactive UI flows (GRN acceptance, Purchase Invoice approval, Supplier Payment, Supplier Advance/Refund, duplicate submission/retry) could not be executed without Chrome remote debugging enabled.
