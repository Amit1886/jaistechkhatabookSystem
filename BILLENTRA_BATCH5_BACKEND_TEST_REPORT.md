# BILLENTRA BATCH 5 — BACKEND TEST REPORT

- **Command:** `manage.py test reports.tests_batch5_step15 --settings=khatapro.test_settings --keepdb -v 2`
- **Result:** `Ran 4 tests in 1.234s — OK` (4 passed, 0 failed, 0 errors) on isolated DB `BILLENTRA_TEST_RUN_ID=phase11b1`.
  - `test_01_universal_search_tenant_isolated` — OK
  - `test_02_financial_summary_distinguishes_draft_and_posted` — OK
  - `test_03_barcode_generation_non_overwrite_and_lookup_isolation` — OK
  - `test_04_offline_qr_generation` — OK