# BILLENTRA UNIVERSAL PRINT & TEMPLATE INVENTORY

**Project:** JaisTech ERP / Billentra ERP  
**Branch:** `phase2-design-production`  
**Audit Date:** 2026-12-01  

---

## 1. Authoritative Print, PDF & Export Entry Points Discovered

| # | App | Module / View | URL / Route | Document Type | Print Mechanism | Download / Export | Existing Template | Status |
|---|---|---|---|---|---|---|---|---|
| 1 | `commerce` | `views.invoice_print` | `/commerce/invoices/<id>/print/` | Invoice | Browser `window.print()` + `universal_print_bar.html` | `render_to_pdf_bytes` (`?format=pdf`) | `commerce/invoice_print.html` / `invoice_pdf.html` | Active |
| 2 | `commerce` | `views.sales_voucher_print` / `download` | `/commerce/sales/voucher/<no>/print/` | Sales Voucher | `universal_print_bar.html` + `document_action_bar.html` | `render_to_pdf_bytes` | `commerce/sales_voucher_print.html` / `sales_voucher_pdf.html` | Active |
| 3 | `commerce` | `views.order_pdf` | `/commerce/orders/<id>/pdf/` | Sales Order | Browser / PDF | `render_to_pdf_bytes` | `commerce/order_pdf.html` | Active |
| 4 | `ledger` | `views.universal_receipt` | `/ledger/receipt/` | Payment / Universal Receipt | `universal_print_bar.html` | `render_to_pdf_bytes` | `ledger/receipt.html` / `receipt_pdf.html` | Active |
| 5 | `accounts` | `views.party_ledger_pdf` | `/accounts/party/<id>/ledger/pdf/` | Customer/Supplier Ledger | `window.print()` | `render_to_pdf_bytes` | `accounts/party_ledger.html` / `party_ledger_pdf.html` | Active |
| 6 | `accounts` | `views.expense_list` | `/accounts/expenses/` | Expense List | `window.print()` | — | `accounts/expense_list.html` | Active |
| 7 | `accounts` | `views.ledger_list` | `/accounts/ledger/` | General Ledger | `window.print()` | — | `accounts/ledger_list.html` | Active |
| 8 | `analytics` | `views.dashboard` | `/analytics/dashboard/` | Analytics Report | `window.print()` | — | `analytics/dashboard.html` | Active |
| 9 | `printer` | `templates/printer/*` | Printer templates | 12 Document Types (Retail, Wholesale, POS, Credit, Purchase, Sales, Estimate, Challan, E-Way, Receipt, Return, Transport) | `_base_print.html` controls bar | — | `templates/printer/*.html` | Active |
| 10 | `platform_reporting` | `export_engine.py` | Reporting exports | Financial & BI Reports | — | `openpyxl` XLSX / CSV | — | Active |
