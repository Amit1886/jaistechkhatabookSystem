# BILLENTRA STEP 38 — NINE PROVIDER OUTPUT MATRIX

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** CONDITIONALLY READY

1. `commerce.invoice_print`: HTML + PDF (`%PDF-`) — **VERIFIED**
2. `commerce.sales_voucher_print`: HTML + PDF — **VERIFIED** (Step 32)
3. `commerce.order_pdf`: PDF — **VERIFIED** (Step 32)
4. `ledger.universal_receipt`: HTML + PDF (`%PDF-`) — **VERIFIED** (`/ledger/receipt/?reference_type=khataapp.Transaction&reference_id=86`)
5. `accounts.party_ledger_pdf`: PDF — **VERIFIED** (Step 32)
6. `pos.thermal_receipt`: ESC/POS payload — **VERIFIED** (software); physical hardware **NOT TESTED**
7. `selfcheckout.order_receipt`: HTML — **VERIFIED** (Step 32)
8. `storefront.ecommerce_invoice`: HTML + PDF — **VERIFIED** (Step 32)
9. `vendors.purchase_order`: HTML — **VERIFIED** (Step 32)
