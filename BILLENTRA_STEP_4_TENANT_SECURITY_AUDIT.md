# BILLENTRA STEP 4 — TENANT SECURITY AUDIT

- **Auth & Permissions:** `@login_required` on `/settings/document-templates/designer/`; `@user_passes_test(is_staff or is_superuser)` on `/admin/document-templates/`.
- **XSS & Injection:** `CustomFieldSanitizer` + `textContent`-only DOM preview + `DocumentTemplateRenderer` category/script checks.
- **Test Safety:** `khatapro.test_safety.TestSafetyViolation` preserved untouched.
