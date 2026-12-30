# BILLENTRA STEP 37 — RECEIPT OUTPUT MATRIX

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Transaction:** `Transaction #86` (`owner_id=1`)  
**Route:** `/ledger/receipt/?reference_type=khataapp.Transaction&reference_id=86`

| Logo | QR | PrinterConfig ID | HTML Status | Logo in HTML | QR in HTML | PDF Status | `%PDF-` |
|---|---|---|---|---|---|---|---|
| ON | ON | 23 | 200 | `false` | `false` | 200 | `true` |
| OFF | ON | 24 | 200 | `false` | `false` | 200 | `true` |
| ON | OFF | 25 | 200 | `false` | `false` | 200 | `true` |
| OFF | OFF | 26 | 200 | `false` | `false` | 200 | `true` |

Note: `owner_id=1` has no uploaded company logo image, so `has_logo` is `false` even when `include_logo=True`. Both HTML and PDF (`&format=pdf`) routes return HTTP 200 with valid `%PDF-` output.
