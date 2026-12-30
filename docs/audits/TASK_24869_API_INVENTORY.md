# TASK 24869 — API & Endpoint Inventory

- **Date**: 2026-12-26
- **Scope**: Audited `commerce/urls.py` and `khataapp/urls.py`

| Method | URL | Route Name | Auth / Gate | Status |
|---|---|---|---|---|
| GET | `/commerce/orders/export-csv/` | `commerce:orders_export_csv` | `@login_required`, `FeatureGate` | **VERIFIED** |
| GET | `/commerce/orders/export-xlsx/` | `commerce:orders_export_xlsx` | `@login_required`, `FeatureGate` | **VERIFIED** |
| GET | `/commerce/quotations/export-csv/` | `commerce:quotations_export_csv` | `@login_required` | **VERIFIED** |
| GET | `/commerce/quotations/export-xlsx/` | `commerce:quotations_export_xlsx` | `@login_required` | **VERIFIED** |
| GET | `/commerce/invoices/export-csv/` | `commerce:invoices_export_csv` | `@login_required` | **VERIFIED** |
| GET | `/commerce/invoices/export-xlsx/` | `commerce:invoices_export_xlsx` | `@login_required` | **VERIFIED** |
| GET | `/commerce/payments/export-csv/` | `commerce:payments_export_csv` | `@login_required` | **VERIFIED** |
| GET | `/commerce/payments/export-xlsx/` | `commerce:payments_export_xlsx` | `@login_required` | **VERIFIED** |
| GET | `/commerce/inventory/export-csv/` | `commerce:inventory_export_csv` | `@login_required` | **VERIFIED** |
| GET | `/commerce/inventory/export-xlsx/` | `commerce:inventory_export_xlsx` | `@login_required` | **VERIFIED** |
| POST | `/commerce/orders/<order_id>/share/` | `commerce:order_create_share_link` | `@login_required`, `FeatureGate` | **VERIFIED** |
| POST | `/commerce/orders/share/<share_id>/revoke/` | `commerce:order_revoke_share_link` | `@login_required`, `owner` | **VERIFIED** |
| GET | `/commerce/shared/<token>/` | `commerce:order_shared_view` | Signed token + DB state | **VERIFIED** |
| GET | `/commerce/invoices/<invoice_id>/pdf/` | `commerce:invoice_pdf` | `@login_required`, `order__owner` | **VERIFIED** |
| GET | `/commerce/invoices/<invoice_id>/export-xml/` | `commerce:invoice_export_cii_xml` | `@login_required`, `order__owner` | **VERIFIED** |
| GET | `/commerce/payments/<payment_id>/print/` | `commerce:payment_receipt_print` | `@login_required`, `invoice__order__owner` | **VERIFIED** |
