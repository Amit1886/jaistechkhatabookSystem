# TASK 24873-R12 — Purchase Return Tests

## 1. Combined Test Run
```powershell
.\.venv\Scripts\python.exe manage.py test commerce.tests_purchase_return_24873_r12 commerce.tests_sales_return_24873_r11 commerce.tests_credit_note_24873_r9 commerce.tests_debit_note_24873_r10 commerce.tests_share_24824 commerce.tests_exports_24829 --settings=khatapro.test_settings --keepdb --verbosity 2
```
- Exit code: `0` (`Ran 20 tests in 97.676s`, `OK`):
  - `commerce.tests_purchase_return_24873_r12`: `3/3` passed
  - `commerce.tests_sales_return_24873_r11`: `3/3` passed
  - `commerce.tests_credit_note_24873_r9`: `3/3` passed
  - `commerce.tests_debit_note_24873_r10`: `3/3` passed
  - `commerce.tests_share_24824`: `7/7` passed
  - `commerce.tests_exports_24829`: `1/1` passed

## 2. System & Migration Checks
- `manage.py check --settings=khatapro.test_settings`: `System check identified no issues (0 silenced).`
- `manage.py makemigrations --check --dry-run --settings=khatapro.test_settings`: `No changes detected`.
