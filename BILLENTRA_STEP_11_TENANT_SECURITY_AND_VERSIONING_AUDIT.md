# BILLENTRA STEP 11 — TENANT SECURITY AND VERSIONING AUDIT
- `@login_required` enforced on `/settings/document-templates/` (`test_unauthenticated_redirect` PASS).
- `UserPrintTemplate` scoped to `request.user`.
- `khatapro.test_safety.TestSafetyViolation` preserved; no migrations or financial records modified.
