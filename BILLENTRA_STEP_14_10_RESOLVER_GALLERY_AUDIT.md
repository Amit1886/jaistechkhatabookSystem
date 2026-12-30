# BILLENTRA STEP 14.10 — RESOLVER & GALLERY AUDIT
- `DocumentTemplateResolver.list_available()` and `resolve()` filter strictly by `document_type=document_category` at the ORM/server level.
- `printer_config/ui_views.py` (`document_templates_settings` `?preview=1` and `save_studio`) validates `document_type` against `PrintDocumentType.choices`.
