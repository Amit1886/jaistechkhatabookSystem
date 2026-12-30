# BILLENTRA STEP 11.1 — AUTHENTICATION AND PERMISSION TESTS
- `StudioEndpointTests.test_unauthenticated_redirect`: **PASS** (anonymous GET `/settings/document-templates/` -> HTTP `302` to login).
- `StudioEndpointTests.test_authenticated_preview_and_save_isolation`: **FAIL** (`302 != 200` on newly created user without onboarding/verification).
