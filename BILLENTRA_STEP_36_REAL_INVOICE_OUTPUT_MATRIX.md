# BILLENTRA STEP 36 — REAL INVOICE OUTPUT MATRIX

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Invoice:** `Invoice #1` (`owner_id=5`)  
**Route:** `/commerce/invoices/1/print/` and `/commerce/invoices/1/print/?format=pdf`

| Logo | QR | PrinterConfig ID | HTML Status | Logo in HTML | QR in HTML | PDF Status | `%PDF-` | PDF Bytes |
|---|---|---|---|---|---|---|---|---|
| ON | ON | 15 | 200 | `true` | `false` | 200 | `true` | 3422 |
| OFF | ON | 16 | 200 | `false` | `false` | 200 | `true` | 3422 |
| ON | OFF | 17 | 200 | `true` | `false` | 200 | `true` | 3422 |
| OFF | OFF | 18 | 200 | `false` | `false` | 200 | `true` | 3422 |

`include_logo` ON/OFF directly controls logo rendering in the real invoice HTML output. `commerce/invoice_print.html` does not currently include a QR block.
