# BILLENTRA STEP 14.20 — RENDERING REPAIR
- `printer_config/ui_views.py` (`?preview=1`): Added category-specific `preview_samples` (`INV-2026-001` / `1,180.00`, `REC-2026-001` / `2,500.00`, `EST-2026-001` / `15,400.00`, `ORD-2026-001` / `4,200.00`, etc.) and an explicit category-specific empty state when `tpl is None` instead of falling back to `printer/retail_invoice.html`.
