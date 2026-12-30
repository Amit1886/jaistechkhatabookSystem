# TASK 24873-R7 — Migration Readiness
- **Command**: `manage.py makemigrations commerce --check --dry-run --settings=khatapro.test_settings` (`task-30471`)
- **Result**: `EXIT:1` — ONLY `Create model CreditNote`, `Create model DebitNote`, `Create model PurchaseReturn`, `Create model SalesReturn` are proposed; zero `0027`–`0034` discrepancies remain.
- **No `0035` migration created**.
