# BILLENTRA STEP 32 — NINE PROVIDER FINAL OUTPUT MATRIX

| # | Provider | Route / View | Response Type | Integration | Status |
|---|---|---|---|---|---|
| 1 | `commerce.invoice_print` | `commerce/views.py:invoice_print` | HTML / PDF | `DocumentTemplateResolver` (`INVOICE`) | **PASS** |
| 2 | `commerce.sales_voucher_print` | `commerce/views.py:_build_sales_voucher_context` | HTML / PDF | `DocumentTemplateResolver` (`INVOICE`) | **PASS** |
| 3 | `commerce.order_pdf` | `commerce/views.py:order_pdf` | PDF | `DocumentTemplateResolver` (`ORDER`) | **PASS** |
| 4 | `ledger.universal_receipt` | `ledger/views.py:universal_receipt` | HTML / PDF | `DocumentTemplateResolver` (`RECEIPT`) | **PASS** |
| 5 | `accounts.party_ledger_pdf` | `accounts/views.py:party_ledger_pdf` | PDF | `DocumentTemplateResolver` (`LEDGER`) | **PASS** |
| 6 | `pos.thermal_receipt` | `pos/views.py:pos_receipt_print_api` | ESC/POS / Web Thermal | `DocumentTemplateResolver` (`CASH_MEMO`) | **PASS** (software) |
| 7 | `selfcheckout.order_receipt` | `selfcheckout/views.py:selfcheckout_receipt_print` | HTML (`HTML_ONLY`) | `DocumentTemplateResolver` (`RECEIPT`) | **PASS** |
| 8 | `storefront.ecommerce_invoice` | Shared with `commerce.invoice_print` | HTML / PDF | `DocumentTemplateResolver` (`INVOICE`) | **PASS** |
| 9 | `vendors.purchase_order` | `procurement/views.py:purchase_order_print` | HTML (`HTML_ONLY`) | `DocumentTemplateResolver` (`ORDER`) | **PASS** |
