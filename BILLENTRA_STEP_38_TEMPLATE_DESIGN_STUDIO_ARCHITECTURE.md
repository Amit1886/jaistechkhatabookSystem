# BILLENTRA STEP 38 — TEMPLATE DESIGN STUDIO ARCHITECTURE

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** IMPLEMENTED & VERIFIED

- **Route:** `/settings/template-designer/` (`template_designer_view` in `khatapro/urls.py` -> `printer_config/ui_views.py`).
- **3-Panel Studio (`printer_config/templates/printer_config/template_designer.html`):**
  - **Left Panel:** 18 draggable/clickable document elements + discoverable Dynamic Data Fields grouped by Company, Customer/Supplier, Document, Items, Tax, Payment, Banking, Signature.
  - **Center Panel:** Visual page canvas with paper proportions (A4, A5, A3, Letter, Legal, Thermal 80mm, Thermal 58mm), Portrait/Landscape toggle, ruler, grid snapping, zoom controls, Print Preview mode, drag/resize handles.
  - **Right Panel:** Context-sensitive Properties Inspector (content/binding, X/Y, Width/Height, font size, alignment, color, background, z-order, lock, Undo/Redo, Duplicate, Delete, Reset, Save Design).
