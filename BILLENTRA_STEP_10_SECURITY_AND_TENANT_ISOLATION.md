# BILLENTRA STEP 10 — SECURITY AND TENANT ISOLATION
- `@login_required` enforced on `document_templates_settings`.
- `UserPrintTemplate` mutations scoped strictly to `request.user`.
- `khatapro.test_safety.TestSafetyViolation` preserved; no financial records or database migrations modified.
