# BILLENTRA STEP 12.2 — TEST FIXTURE REPORT
- Updated `printer_config/tests_universal_templates.py` with deterministic slugs (`ut-inv-a`, `ut-ord-b`, `ut-rec-c`, `ut-inv-z`, `ut-priv-a`, `ut-disabled`).
- Preserved `PrintDocumentType.ORDER_SLIP`, `_base_print.html` `{% firstof document_date date "-" %}`, and `ui_views.py` `?preview=1` `document_date`.
