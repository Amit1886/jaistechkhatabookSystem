# BILLENTRA STEP 13 — ROOT CAUSE REPORT
- `save_studio` in `printer_config/ui_views.py` previously updated only `UserPrintTemplate(template=tpl)` without persisting `primary_color`, `locale`, or `studio_options` into `PrintTemplate.json_config`, and `document_templates_settings.html` initialized `currentColor` to `"#4953CF"` instead of reading the saved `json_config.studio.primary_color`.
