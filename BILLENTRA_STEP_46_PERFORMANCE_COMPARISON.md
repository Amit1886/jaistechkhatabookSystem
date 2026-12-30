# BILLENTRA STEP 46 — PERFORMANCE COMPARISON

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** PASS

| Endpoint | Step 45 (ms) | Step 46 (ms) |
|---|---|---|
| Invoice HTML (`/commerce/invoices/1/print/`) | 27.8 | 3805.3 (cold first request) |
| Invoice PDF (`/commerce/invoices/1/print/?format=pdf`) | 81.7 | 78.2 |
| Receipt HTML (`/ledger/receipt/?reference_type=khataapp.Transaction&reference_id=86`) | 19.4 | 20.2 |
| Receipt PDF (`...&format=pdf`) | 144.2 | 154.5 |
