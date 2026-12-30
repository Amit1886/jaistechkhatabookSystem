# TASK 24873-R9 — Credit Note Tests

## 1. Credit Note Focused Tests
```powershell
.\.venv\Scripts\python.exe manage.py test commerce.tests_credit_note_24873_r9 --settings=khatapro.test_settings --keepdb --verbosity 2
```
- Exit code: `0` (`Ran 3 tests in 6.322s`, `OK`):
  - `test_create_validate_and_prevent_excessive_or_cancelled_invoice_credit` — `ok`
  - `test_approval_posts_balanced_idempotent_ledger_without_stock_change` — `ok`
  - `test_tenant_isolation_views_api_and_pdf_print` — `ok`

## 2. Regression Suite & Checks
- `commerce.tests_share_24824` + `commerce.tests_exports_24829`: `8/8` passed (`OK` in `task-30573`).
- `manage.py check --settings=khatapro.test_settings`: `System check identified no issues (0 silenced).`
- `manage.py makemigrations --check --dry-run --settings=khatapro.test_settings`: `No changes detected`.
