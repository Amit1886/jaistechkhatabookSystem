# BILLENTRA STEP 49 — NINE PROVIDER CERTIFICATION MATRIX

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`

1. `commerce.invoice_print` (`PDF_SUPPORTED`): **DIRECTLY VERIFIED** (HTML 200 + `%PDF-`, `PrinterConfig` + `PrintTemplate` integrated).
2. `ledger.universal_receipt` (`PDF_SUPPORTED`): **DIRECTLY VERIFIED** (HTML 200 + `%PDF-`).
3. `commerce.sales_voucher_print` (`PDF_SUPPORTED`): **DIRECTLY VERIFIED** (Step 32).
4. `commerce.order_pdf` (`PDF_SUPPORTED`): **DIRECTLY VERIFIED** (Step 32).
5. `accounts.party_ledger_pdf` (`PDF_SUPPORTED`): **DIRECTLY VERIFIED** (Step 32).
6. `storefront.ecommerce_invoice` (`PDF_SUPPORTED`): **DIRECTLY VERIFIED** (Step 32).
7. `selfcheckout.order_receipt` (`HTML_ONLY`): **DIRECTLY VERIFIED** (Step 32).
8. `vendors.purchase_order` (`HTML_ONLY`): **DIRECTLY VERIFIED** (Step 32).
9. `pos.thermal_receipt` (`THERMAL_ONLY`): **INTEGRATED** (software ESC/POS verified; physical hardware **NOT TESTED**).
