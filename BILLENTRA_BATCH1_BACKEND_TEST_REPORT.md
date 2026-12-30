# BILLENTRA BATCH 1 — BACKEND TEST REPORT

**Isolated Test DB:** `BILLENTRA_TEST_RUN_ID=phase11b1` (`C:\Users\hp\AppData\Local\Temp\billentra-isolated-tests\django-test-phase11b1.sqlite3`)

## Suites Executed
1. `procurement.tests_batch1_closure` (2 tests)
2. `procurement.tests_step11b2_subphase2_idempotency` (8 tests)
3. `procurement.tests_step11b2_subphase1_ownership` (12 tests)
4. `procurement.tests_step11b1_matching` (31 tests)

**Total:** `Ran 53 tests in 102.289s — OK` (53 passed, 0 failed, 0 errors; executed in `task-12195`).
- **Migrations Drift Check:** `manage.py makemigrations --check --dry-run --settings=khatapro.test_settings` → `No changes detected`.
- **PostgreSQL Concurrency:** Not executed (`pg_isready` / `psql` unavailable in this environment; documented as external dependency).
