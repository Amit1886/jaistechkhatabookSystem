# BILLENTRA STEP 12 — RESOLVER RENDERER INTEGRATION
- All 9 providers route through `DocumentTemplateResolver`, `DocumentContextBuilder`, and `DocumentTemplateRenderer`.
- Note: `printer_config.tests_universal_templates` errored on `PrintDocumentType.ORDER` (`AttributeError: ORDER` in legacy test fixture).
