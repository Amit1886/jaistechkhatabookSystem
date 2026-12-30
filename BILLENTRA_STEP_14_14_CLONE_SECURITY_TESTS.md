# BILLENTRA STEP 14.14 — CLONE & SECURITY TESTS
- `DesignerSaveAndCloningTests.test_designer_clones_global_and_blocks_cross_user_edit`: **PASS**
  - User 1 clones global `PrintTemplate` -> HTTP `200`, new user-owned `template_id` returned.
  - User 2 attempts to edit User 1's private clone -> HTTP `403 Forbidden`.
