# BILLENTRA STEP 50 — CURRENT DESIGN GAP AUDIT

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**HEAD:** `fa15a2434c66e06d0ce858ef89fb39a211cdc637`

- Identified that `ledger.views.universal_receipt` previously resolved `PrintDocumentType.RECEIPT` even when `reference_type=commerce.Invoice`.
- Fixed `universal_receipt` in `ledger/views.py` to resolve `PrintDocumentType.INVOICE` for `commerce.Invoice` and `PrintDocumentType.RECEIPT` for `khataapp.Transaction`.
