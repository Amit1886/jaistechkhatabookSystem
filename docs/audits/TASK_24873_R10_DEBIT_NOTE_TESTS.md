# TASK 24873-R10 — Debit Note Tests

## 1. Combined Test Run
```powershell
.\.venv\Scripts\python.exe manage.py test commerce.tests_debit_note_24873_r10 commerce.tests_credit_note_24873_r9 commerce.tests_share_24824 commerce.tests_exports_24829 --settings=khatapro.test_settings --keepdb --verbosity 2
```
- Exit code: `0` (`Ran 14 tests in 63.013s`, `OK`):
  - `commerce.tests_debit_note_24873_r10`: `3/3` passed
  - `commerce.tests_credit_note_24873_r9`: `3/3` passed
  - `commerce.tests_share_24824`: `7/7` passed
  - `commerce.tests_exports_24829`: `1/1` passed

## 2. System & Migration Checks
- `manage.py check --settings=khatapro.test_settings`: `System check identified no issues (0 silenced).`
- `manage.py makemigrations --check --dry-run --settings=khatapro.test_settings`: `No changes detected`.
