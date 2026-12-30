# BILLENTRA STEP 55.22 — CRM POSTGRESQL MIGRATION COMPATIBILITY REPORT

**Project:** JaisTech ERP / Billentra  
**Root:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`  
**Branch:** `phase2-design-production`  
**Final Verdict:** **FIX IMPLEMENTED — READY FOR STAGING MIGRATION RETRY**

---

## 1. Root Cause

`crm/migrations/0006_ensure_deal_company_column.py` (`_add_deal_company`) executed SQLite-only `cursor.execute("PRAGMA table_info(crm_deal)")`, which fails on PostgreSQL with `psycopg.errors.SyntaxError: syntax error at or near "PRAGMA"`.

---

## 2. Exact Code Changes

- `crm/migrations/0006_ensure_deal_company_column.py`:
  - Replaced `PRAGMA table_info(crm_deal)` with `db.introspection.table_names()` and `db.introspection.get_table_description(cursor, "crm_deal")`.
  - Uses `bigint` on PostgreSQL (`integer` on SQLite) when adding `company_id` with `REFERENCES "core_settings_companysettings"(id) DEFERRABLE INITIALLY DEFERRED`.
  - Preserves idempotency: skips `ALTER TABLE` if `company_id` already exists.
- `crm/tests_migration_0006.py`:
  - Added `CrmMigration0006Tests` (4 tests).

---

## 3. Other SQLite-Only Migration Audit

Repo-wide scan for `PRAGMA` / `sqlite_master` across `migrations/*.py` found:
- `content_studio/migrations/0007_repair_legacy_designelement_schema.py` (`PRAGMA foreign_keys = OFF/ON`) — already applied on staging (`content_studio.0001`–`0013` passed).
- `content_studio/migrations/0008_repair_legacy_usagerecord_schema.py` (`PRAGMA foreign_keys = OFF/ON`) — already applied on staging (`content_studio.0001`–`0013` passed).

---

## 4. Verification Results

- **Focused unit tests (`crm.tests_migration_0006` + `content_studio.tests_migration_0005`):** **13/13 PASSED** (`Ran 13 tests in 0.793s — OK`; PostgreSQL vendor mocked, SQLite real).
- **`python manage.py check`:** **PASS** (`System check identified no issues (0 silenced).`)
- **`python manage.py makemigrations --check --dry-run`:** **PASS** (`No changes detected`)
- **Real PostgreSQL integration:** **NOT RUN** (no migrations executed against staging or local `db.sqlite3`).

---

## 5. Safety Confirmations

- **Staging PostgreSQL modified:** NO
- **Local `db.sqlite3` modified:** NO

---

## 6. Exact Next Staging Commands (Normal Windows PowerShell)

```powershell
Set-Location "C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
docker compose -f docker-compose.staging.yml build web
docker compose -f docker-compose.staging.yml up -d db_staging redis_staging web
docker compose -f docker-compose.staging.yml exec web python manage.py migrate
```
