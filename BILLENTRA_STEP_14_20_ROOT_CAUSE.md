# BILLENTRA STEP 14.20 — ROOT CAUSE
- `printer_config/ui_views.py` (`?preview=1`) previously hardcoded `"document_number": "PREVIEW-2026-001"` and omitted `total_amount` (causing `0.00`), and fell back to `"printer/retail_invoice.html"` whenever `tpl is None`, causing unconfigured categories to render an Invoice preview.
