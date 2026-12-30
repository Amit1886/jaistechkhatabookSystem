# BILLENTRA STEP 14.12 — TEMPLATE STUDIO IMPLEMENTATION
- `printer_config/ui_views.py` (`template_designer_view`): Sets `created_by=request.user`, preserves `name` and `html_template` when provided, and updates `UserPrintTemplate` per `(request.user, category)`.
