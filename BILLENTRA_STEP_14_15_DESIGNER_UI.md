# BILLENTRA STEP 14.15 — DESIGNER UI
- `template_designer_view` in `printer_config/ui_views.py` now passes `selected_category`, `available_templates`, `selected_template`, and `gallery_templates_json` to `printer_config/template_designer.html`.
- `document_templates_settings.html` gallery cards link directly to `/settings/document-templates/designer/?category=...&template_id=...`.
