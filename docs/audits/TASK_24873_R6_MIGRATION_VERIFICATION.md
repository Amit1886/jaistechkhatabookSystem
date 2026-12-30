# TASK 24873-R6 — Migration Verification
- **Command**: `manage.py makemigrations commerce --check --dry-run --settings=khatapro.test_settings` (`task-30471`)
- **Result**: `EXIT:1` — ONLY `Create model CreditNote / DebitNote / PurchaseReturn / SalesReturn` remain; zero historical `0027`–`0034` discrepancies.
