# BILLENTRA STEP 36 — RENDERER SETTINGS TRACE

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** FIXED & VERIFIED

## Pipeline Trace

`PrinterConfig` (`user=request.user, is_default=True`) → `commerce.views.invoice_print` → `include_logo` / `include_qr` context → `commerce/templates/commerce/invoice_print.html` → HTML & PDF output.

## Defect Found & Fixed

- `commerce/views.py` (`invoice_print`) previously called `DocumentTemplateResolver.resolve(...)` without reading `PrinterConfig`, and `commerce/templates/commerce/invoice_print.html` checked `{% if company.logo %}` without checking `include_logo`.
- Updated `invoice_print` to resolve `PrinterConfig` for `request.user` and pass `printer_config`, `include_logo`, and `include_qr` into `context`.
- Updated `commerce/templates/commerce/invoice_print.html` line 18 to `{% if company.logo and include_logo %}`.
