# BILLENTRA STEP 37 — REGRESSION REPORT

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** PASS

- **Database Integrity (`PRAGMA integrity_check`):** `ok`
- **Step 36 Invoice HTML/PDF:** Verified intact (`Invoice #1` `owner_id=5` respects `include_logo` ON/OFF and generates valid `%PDF-`).
- **Step 35 Print Settings & Document Templates:** Verified intact (`form#printer-settings-form` persists `include_logo` and `include_qr` across reload).
- **Tenant Isolation:** `admin` (`id=2`) denied `/commerce/invoices/1/print/` with HTTP 404.
- **Financial/Ledger Records:** Unmodified.
