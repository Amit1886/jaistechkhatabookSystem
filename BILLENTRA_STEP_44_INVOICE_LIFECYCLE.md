# BILLENTRA STEP 44 — INVOICE LIFECYCLE

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** PASS

- Saved custom invoice design (`fontSize: 28`, `color: "#0f766e"`) via `POST /settings/template-designer/` (`inv_save_ok: true`).
- Rendered `/commerce/invoices/1/print/` as `owner_id=5` (`inv_html_ok: true`) and `/commerce/invoices/1/print/?format=pdf` (`inv_pdf_ok: true`, `%PDF-`).
