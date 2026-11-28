# BILLENTRA — GLOBAL SMART PAGE ROUTE COVERAGE

**Branch:** `phase2-design-production` | **HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`

All 15 target routes are integrated with `static/css/smart_page.css`, `static/js/smart_page.js`, and `templates/core/components/smart_page_header.html` (or `universal_print_bar.html`):

| # | Route | Template | Smart Page Status |
|---|-------|----------|-------------------|
| 1 | `/procurement/reorder/rules/create/?product=1` | `procurement/templates/procurement/reorder_rule_form.html` | Integrated |
| 2 | `/procurement/reorder/calc/1/` | `procurement/templates/procurement/reorder_calculation_detail.html` | Integrated |
| 3 | `/procurement/reorder/rules/30/edit/` | `procurement/templates/procurement/reorder_rule_form.html` | Integrated |
| 4 | `/procurement/reorder/rules/create/` | `procurement/templates/procurement/reorder_rule_form.html` | Integrated |
| 5 | `/procurement/reorder/calc/29/` | `procurement/templates/procurement/reorder_calculation_detail.html` | Integrated |
| 6 | `/commerce/add-payment/?invoice_id=144` | `commerce/templates/commerce/add_payment.html` | Integrated |
| 7 | `/commerce/invoices/add/` | `commerce/templates/commerce/add_invoice.html` | Integrated |
| 8 | `/commerce/add-payment/` | `commerce/templates/commerce/add_payment.html` | Integrated |
| 9 | `/ai-tools/ocr/` | `ai_ocr/templates/ai_ocr/dashboard.html` | Integrated |
| 10 | `/commerce/products/bulk-upload/` | `commerce/templates/commerce/product_bulk_upload.html` | Integrated |
| 11 | `/app/suppliers/332/ledger/` | `khataapp/templates/khataapp/payables/supplier_ledger.html` | Integrated |
| 12 | `/app/suppliers/payments/entry/?supplier_id=332` | `khataapp/templates/khataapp/payables/payment_entry.html` | Integrated |
| 13 | `/analytics/dashboard/` | `analytics/templates/analytics/dashboard.html` | Integrated |
| 14 | `/app/transactions/edit/88/` | `khataapp/templates/khataapp/transaction_edit.html` | Integrated |
| 15 | `/ledger/receipt/?reference_type=khataapp.Transaction&reference_id=88` | `templates/ledger/receipt.html` | Integrated (`universal_print_bar.html`) |
