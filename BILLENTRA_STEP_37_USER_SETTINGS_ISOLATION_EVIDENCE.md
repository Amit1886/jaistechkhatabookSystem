# BILLENTRA STEP 37 — USER SETTINGS ISOLATION EVIDENCE

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** PASS

## Two-User Isolation Test

- **User A (`id=5`, `inv_owner`):** `PrinterConfig(include_logo=False, include_qr=True)` -> `/commerce/invoices/1/print/` rendered `has_logo = false`.
- **User B (`id=1`, `txn_owner`):** `PrinterConfig(include_logo=True, include_qr=False)` -> `/ledger/receipt/?reference_type=khataapp.Transaction&reference_id=86` returned HTTP 200 independently.
- **Tenant Access Denial:** `admin` (`id=2`) requesting `/commerce/invoices/1/print/` (`owner_id=5`) returned **HTTP 404**.
- Temporary `PrinterConfig` test rows were deleted and original `is_default` flags restored.
