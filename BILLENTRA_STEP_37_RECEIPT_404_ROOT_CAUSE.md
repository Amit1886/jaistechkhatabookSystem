# BILLENTRA STEP 37 — RECEIPT 404 ROOT CAUSE

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** RESOLVED

## Root Cause

- Step 36 probed `/ledger/universal-receipt/86/`, which is not a registered URL.
- In `ledger/urls.py` line 8, the registered route is:
  `path("receipt/", views.universal_receipt, name="receipt")`
- Therefore, the actual application URL is `/ledger/receipt/?reference_type=khataapp.Transaction&reference_id=86` (or `88`).
- Both `Transaction #86` (`owner_id=1`) and `Transaction #88` exist in `db.sqlite3`. When accessed by the authorized owner at `/ledger/receipt/?reference_type=khataapp.Transaction&reference_id=86`, it returns **HTTP 200** for HTML and **HTTP 200** (`%PDF-`) for `&format=pdf`.
