# BILLENTRA STEP 14.12 — ROOT CAUSE REPORT
1. `template_designer_view` in `printer_config/ui_views.py` saved `"html_template": "<!-- studio-layout -->"` without setting `created_by=request.user`.
2. `document_templates_settings.html` gallery cards used a static colored bar instead of a live rendered miniature thumbnail, and lacked an `Edit` link to `/settings/document-templates/designer/?category=...&template_id=...`.
