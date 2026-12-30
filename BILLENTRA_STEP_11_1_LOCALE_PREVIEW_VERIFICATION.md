# BILLENTRA STEP 11.1 — LOCALE PREVIEW VERIFICATION
- `DesignSystemAndLocaleTests.test_locale_profiles_and_formatting`: **PASS** (all 5 locale profiles `en-IN`, `en-US`, `en-GB`, `de-DE`, `ar-AE` RTL verified).
- `printer_config/ui_views.py` `?preview=1` passes `locale_profile` and `"document_number": "PREVIEW-2026-001"` to `DocumentContextBuilder.build()`.
