# BILLENTRA STEP 17 — SELLER ERP ARCHITECTURE & IMPLEMENTATION

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Date:** 2026-12-01  

## Architecture Decision
- Step 16 confirmed `SELLER_ROUTES = 0` (`NOT IMPLEMENTED` as a standalone Seller ERP module).
- **Reuse Strategy:** Rather than creating duplicate financial ledgers, payment gateways, or wallet tables, Seller ERP functionality can reuse:
  - `khataapp.Party` (entity & tenant ownership)
  - `commerce.Order` / `commerce.Invoice` (orders & invoices)
  - `commission` app (commission calculation)
  - `khataapp.SupplierPayment` / `wallet` (settlements & payouts)
- No duplicate Seller tables or migrations were added in Step 17.
