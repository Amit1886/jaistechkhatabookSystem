# BILLENTRA — FINAL POSTGRESQL VERIFICATION

- **Status:** `BLOCKED / NOT VERIFIED`
- **Command Executed:** `Get-Command pg_isready,psql -ErrorAction SilentlyContinue`
- **Result:** Neither `pg_isready` nor `psql` is installed or available on PATH in this Windows environment.
- **SQLite Substitution Policy:** SQLite `select_for_update()` was NOT substituted for PostgreSQL concurrency verification.
- **Safe Local Setup Instructions:**
  1. Install PostgreSQL 15+ locally or start a Docker container: `docker run -d --name billentra-pg -e POSTGRES_PASSWORD=postgres -p 5432:5432 postgres:16`.
  2. Create an isolated test database `billentra_test` and set `DATABASE_URL=postgres://postgres:postgres@127.0.0.1:5432/billentra_test`.
  3. Run the concurrency suite: `python manage.py test procurement.tests_step11b2_subphase2_idempotency --settings=khatapro.test_settings`.