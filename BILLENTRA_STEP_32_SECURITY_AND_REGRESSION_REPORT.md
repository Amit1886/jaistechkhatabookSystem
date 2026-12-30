# BILLENTRA STEP 32 — SECURITY AND REGRESSION REPORT

- **Tenant Isolation:** Private templates filtered by `created_by=user`; `UserPrintTemplate` and `PrinterConfig` scoped by `user=request.user`; `get_object_or_404(..., owner=request.user)` enforced on document views.
- **XSS & Sanitization:** `DocumentTemplateRenderer` blocks `<script` / `javascript:` (`Unsafe script blocked in template id=9003`) and falls back safely; `CustomFieldSanitizer` escapes HTML and strips `on*=` / `javascript:`.
- **Boolean Print Settings:** `|default_if_none:True` in `_base_print.html` verified (`LOGO_ON/OFF`, `QR_ON/OFF`, `POS_MODE_ON/OFF`).
- **Database & TestSafety:** `db.sqlite3` untouched (`PRAGMA integrity_check = ok`); `khatapro.test_safety.TestSafetyViolation` preserved.
