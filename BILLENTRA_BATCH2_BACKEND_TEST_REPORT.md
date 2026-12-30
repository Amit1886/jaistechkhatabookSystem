# BILLENTRA BATCH 2 — BACKEND TEST REPORT

- **Command:** `manage.py test commerce.tests_batch2_pricing_and_traceability --settings=khatapro.test_settings --keepdb -v 2`
- **Result:** `Ran 7 tests in 3.118s — OK` (7 passed, 0 failed, 0 errors) on isolated DB `BILLENTRA_TEST_RUN_ID=phase11b1`.
  - `Batch2PricingTests` (5/5 OK): Basic profit/margin/markup, zero-cost/zero-sale guards, GST-inclusive + freight landed cost, min selling price + staff override, price history + customer price tenant isolation.
  - `Batch2TraceabilityTests` (2/2 OK): Full batch traceability chain + Hindi summary, missing historical link honest fallback.