# BILLENTRA STEP 11.1 — REDIRECT ROOT CAUSE REPORT
- `StudioEndpointTests.test_authenticated_preview_and_save_isolation` returned HTTP `302` for a freshly created `User.objects.create_user(...)` without onboarding/verification state.
- Additionally, `?preview=1` fallback rendering hit `VariableDoesNotExist: document_number` when `tpl` was `None`; fixed in `printer_config/ui_views.py` by providing `"document_number": "PREVIEW-2026-001"`.
