# TASK 24870 — Financial Integrity Report

- **Task ID**: 24870
- **Date**: 2026-12-26
- **Authoritative Service**: `compute_invoice_payment_status()` in `commerce/export_utils.py`.
- **Reconciliation (`local_ui_uat.sqlite3`)**:
  - `Invoice` #15 (`INV-UAT-24835`): `amount = 500.00`.
  - `Payment` #16 (`PAY-UAT-24835`, `is_deleted=False`): `amount = 250.00`.
  - `Sum(payments) = 250.00`; `Outstanding = 500.00 - 250.00 = 250.00`; Status = `PARTIAL PAID`.
  - Verified in both `commerce:invoice_pdf` and `commerce:payment_receipt_print` via PyMuPDF (`fitz`).
