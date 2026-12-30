# TASK 24871 — Supplier Ledger Report

- **Date**: 2026-12-26
- **Route**: `khataapp:supplier_outstanding_ledger` (`/app/suppliers/7/ledger/`)
- **UAT Fixture**: `Party` #7 (`UAT Supplier 24871`, `party_type='supplier'`) in `local_ui_uat.sqlite3` (`khatapro.local_ui_test_settings`).
- **Owner Access**: `200`, `HAS_SUP_NAME: True` (**PASS**).
- **Cross-Tenant Access (`uat_other_24839`)**: `404` (**PASS**).
