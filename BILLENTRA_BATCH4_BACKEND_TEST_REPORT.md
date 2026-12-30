# BILLENTRA BATCH 4 — BACKEND TEST REPORT

- **Command:** `manage.py test commission.tests_batch4_partner_commission --settings=khatapro.test_settings --keepdb -v 2`
- **Result:** `Ran 5 tests in 0.029s — OK` (5 passed, 0 failed, 0 errors) on isolated DB `BILLENTRA_TEST_RUN_ID=phase11b1`.
  - `test_01_hierarchy_validation_rejects_circular_and_self_parent` — OK
  - `test_02_percentage_fixed_and_missing_rate_commission` — OK
  - `test_03_cancelled_and_unposted_excluded` — OK
  - `test_04_payout_sod_and_idempotency` — OK
  - `test_05_hindi_summary_and_existing_models` — OK