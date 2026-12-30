# BILLENTRA STEP 14.12 — GALLERY & PREVIEW IMPLEMENTATION
- `printer_config/templates/printer_config/document_templates_settings.html`: Gallery cards now render live scaled `?preview=1` iframe thumbnails (`loading="lazy"`, `scale(0.32)`) and include an `Edit` link to `/settings/document-templates/designer/?category=...&template_id=...`.
