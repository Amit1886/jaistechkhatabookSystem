# BILLENTRA BATCH 3 — BACKEND TEST REPORT

- **Command:** `manage.py test khataapp.tests_batch3_settlement --settings=khatapro.test_settings --keepdb -v 2`
- **Result:** `Ran 3 tests in 1.539s — OK` (3 passed, 0 failed, 0 errors) on isolated DB `BILLENTRA_TEST_RUN_ID=phase11b1`.
  - `test_01_supplier_financial_summary_excludes_draft_invoices` — OK
  - `test_02_sales_based_settlement_excludes_unsold_stock_and_never_fabricates_rate` — OK
  - `test_03_payment_hold_hindi_banner` — OK