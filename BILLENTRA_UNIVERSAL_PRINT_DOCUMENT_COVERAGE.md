# BILLENTRA — UNIVERSAL PRINT DOCUMENT COVERAGE

**Branch:** `phase2-design-production` | **HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`

## Shared Print Foundation
- `templates/printer/_base_print.html` — Base print layout.
- `templates/core/components/universal_print_bar.html` — Shared print bar with Print / Save PDF, Server PDF download, Paper Size (`A4`, `80mm`, `58mm`, `A5`), and Orientation (`portrait`, `landscape`).
- `static/css/smart_page.css` — `@media print` rules hiding `.sidebar`, `.navbar`, `.no-print`, `#omniSearchModal`, `.floating-search-btn`.
- `accounts/utils.py:render_to_pdf_bytes` — Server-side PDF generation via `xhtml2pdf`.

## Document Types Covered
- Ledger Receipt (`templates/ledger/receipt.html` + `templates/ledger/receipt_pdf.html`) — Integrated with `universal_print_bar.html`.
- Printer templates (`templates/printer/*.html`): `retail_invoice.html`, `wholesale_invoice.html`, `pos_invoice.html`, `credit_invoice.html`, `purchase_voucher.html`, `sales_voucher.html`, `estimate_quotation.html`, `delivery_challan.html`, `eway_bill.html`, `payment_receipt.html`, `return_bill.html`, `transport_receipt.html`.
