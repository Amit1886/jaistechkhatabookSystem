# BILLENTRA STEP 16 — BACKEND REGRESSION REPORT

- **Command:** `manage.py test procurement.tests_batch1_closure procurement.tests_step11b2_subphase2_idempotency procurement.tests_step11b2_subphase1_ownership procurement.tests_step11b1_matching commerce.tests_batch2_pricing_and_traceability khataapp.tests_batch3_settlement commission.tests_batch4_partner_commission reports.tests_batch5_step15 --settings=khatapro.test_settings --keepdb -v 2`
- **Result:** `Ran 72 tests in 109.209s — OK` (72 passed, 0 failed, 0 errors).
- **Known Pre-Existing Exceptions:** `EX-11A-01` (accounts `post_migrate` fixture collision) and `EX-11A-02` (missing billing URL mounts) remain documented outside this 72-test suite.