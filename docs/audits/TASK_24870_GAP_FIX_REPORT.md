# TASK 24870 — Gap Fix Report

- **Task ID**: 24870
- **Date**: 2026-12-26
- **Environment**: Branch `phase2-design-production`, Python `3.11.6`, Django `5.2.5`, SQLite (`khatapro.test_settings` / `khatapro.local_ui_test_settings`).
- **Active `db.sqlite3`**: Untouched.

## Gaps Addressed Across Task 24869 → 24870
1. **P1 — Credit / Debit / Return Notes**: Confirmed `ReturnNote`, `CreditNote`, `DebitNote` model classes do not exist in `commerce/models.py`; print routes exist in `commerce/urls.py`. Classified **NOT IMPLEMENTED** (no parallel models created).
2. **P1 — Supplier Outstanding Ledger**: `khataapp:supplier_outstanding_ledger` verified as `404` on customer `Party` #6; no supplier UAT fixture seeded in `local_ui_uat.sqlite3`. Classified **NOT TESTED**.
3. **P2 — Purchase Order & Sales Voucher Permissions**: Verified via `commerce.tests_share_24824` (`task-30201`, 7/7 tests OK): Owner `200`, Unentitled ordinary user `302` → `billing:upgrade_plan`, Cross-tenant superuser `404`.
4. **P2 — Direct Local Printer**: Kept OPT-IN and disabled (**NOT CONFIGURED**); Browser Printing operational.
5. **P3 — Port `8080`**: External listener untouched (**BLOCKED / EXTERNAL / NOT VERIFIED**).
