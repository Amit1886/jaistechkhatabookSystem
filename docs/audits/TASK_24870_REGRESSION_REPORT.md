# TASK 24870 — Regression Report

- **Task ID**: 24870
- **Date**: 2026-12-26
- **Command**: `.\.venv\Scripts\python.exe manage.py test commerce.tests_share_24824 commerce.tests_exports_24829 --settings=khatapro.test_settings --keepdb` (`task-30188`)
- **Result**: `Ran 7 tests in 43.742s — OK`
- **Coverage**:
  - `DocumentShareLink` + `DocumentShareAudit` lifecycle, expiry, revocation, `cache.clear()` & restart persistence.
  - Universal CSV/XLSX exports across Orders, Quotations, Invoices, Payments, Inventory (`openpyxl`, formula-injection protection, cross-tenant isolation).
  - Purchase Order & Sales Voucher owner access (`200`), unentitled redirect (`302`), and cross-tenant superuser denial (`404`).
