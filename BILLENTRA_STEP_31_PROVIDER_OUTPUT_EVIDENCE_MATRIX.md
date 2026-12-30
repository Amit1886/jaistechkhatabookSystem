# BILLENTRA STEP 31 — PROVIDER OUTPUT EVIDENCE MATRIX

| # | Provider | Capability | Integration | Output Evidence |
|---|---|---|---|---|
| 1 | `commerce.invoice_print` | `PDF_SUPPORTED` | **INTEGRATED** | `commerce/invoice_pdf.html` + `DocumentTemplateResolver` |
| 2 | `commerce.sales_voucher_print` | `PDF_SUPPORTED` | **INTEGRATED** | `commerce/sales_voucher_pdf.html` + `DocumentTemplateResolver` |
| 3 | `commerce.order_pdf` | `PDF_SUPPORTED` | **INTEGRATED** | `commerce/order_pdf.html` + `DocumentTemplateResolver` |
| 4 | `ledger.universal_receipt` | `PDF_SUPPORTED` | **INTEGRATED** | `ledger/receipt_pdf.html` + `DocumentTemplateResolver` |
| 5 | `accounts.party_ledger_pdf` | `PDF_SUPPORTED` | **INTEGRATED** | `accounts/party_ledger_pdf.html` + `DocumentTemplateResolver` |
| 6 | `pos.thermal_receipt` | `THERMAL_ONLY` | **INTEGRATED** | `pos_receipt_print_api` + `DocumentTemplateResolver` |
| 7 | `selfcheckout.order_receipt` | `HTML_ONLY` (route) | **INTEGRATED** | `selfcheckout_receipt_print` → `printer/payment_receipt.html` (`HTML_LOGO_ON=True`, `HTML_QR_OFF=True`) |
| 8 | `storefront.ecommerce_invoice` | `PDF_SUPPORTED` (shared) | **INTEGRATED** | Shares `commerce.invoice_print` |
| 9 | `vendors.purchase_order` | `HTML_ONLY` (route) | **INTEGRATED** | `purchase_order_print` → `printer/purchase_voucher.html` (`HTML_LOGO_ON=True`, `HTML_QR_OFF=True`) |
