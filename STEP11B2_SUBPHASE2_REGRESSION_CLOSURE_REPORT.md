# PHASE 11B-2 SUBPHASE 2 — REGRESSION CLOSURE REPORT

**Status:** `CLOSED — 51/51 PASSED`  
**Isolated Test Database:** `BILLENTRA_TEST_RUN_ID=phase11b1` (`C:\Users\hp\AppData\Local\Temp\billentra-isolated-tests\django-test-phase11b1.sqlite3`)

## 1. Legacy Phase 11B-1 Test Corrections (`procurement/tests_step11b1_matching.py`)
Three legacy tests previously created `PurchaseInvoice` with `status="posted"` before calling `ThreeWayMatchingService.perform_match(...)`:
- `test_05_single_grn_two_partial_invoices_clean`
- `test_06_cumulative_overbilling_across_two_invoices`
- `test_23_regression_grn42_and_tax_err_never_false_matched`

Because Subphase 2 intentionally blocks `perform_match(...)` on already-`posted` invoices (`ValidationError: Cannot match invoice '...' in 'posted' status.`), those 3 test fixtures were updated to create the invoice in `status="draft"` before matching. **No production validation was weakened.**

## 2. Full Verification Run
Command:
```powershell
$env:BILLENTRA_TEST_RUN_ID="phase11b1"
.venv\Scripts\python.exe manage.py test procurement.tests_step11b1_matching procurement.tests_step11b2_subphase1_ownership procurement.tests_step11b2_subphase2_idempotency --settings=khatapro.test_settings --keepdb -v 2
```
Result: **`Ran 51 tests in 181.469s — OK`**
- `procurement.tests_step11b1_matching`: **31/31 PASSED**
- `procurement.tests_step11b2_subphase1_ownership`: **12/12 PASSED**
- `procurement.tests_step11b2_subphase2_idempotency`: **8/8 PASSED**
