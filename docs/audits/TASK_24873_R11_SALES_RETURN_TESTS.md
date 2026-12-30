# TASK 24873-R11 — Sales Return Tests

## 1. Sales Return Focused Tests
```powershell
.\.venv\Scripts\python.exe manage.py test commerce.tests_sales_return_24873_r11 --settings=khatapro.test_settings --keepdb --verbosity 2
```
- Exit code: `0` (`Ran 3 tests in 5.352s`, `OK`):
  - `test_partial_return_and_excess_qty_rejection` — `ok`
  - `test_saleable_approval_posts_stock_and_ledger_and_reversal` — `ok`
  - `test_damaged_return_does_not_restock_and_tenant_isolation_and_pdf` — `ok`

## 2. Regression & System Checks (from `task-30655`)
- `commerce.tests_credit_note_24873_r9`: `3/3` passed
- `commerce.tests_debit_note_24873_r10`: `3/3` passed
- `commerce.tests_share_24824` + `commerce.tests_exports_24829`: `8/8` passed
- `manage.py check --settings=khatapro.test_settings`: `System check identified no issues (0 silenced).`
- `manage.py makemigrations --check --dry-run --settings=khatapro.test_settings`: `No changes detected`.
