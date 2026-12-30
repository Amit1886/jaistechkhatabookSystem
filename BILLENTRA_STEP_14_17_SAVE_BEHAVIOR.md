# BILLENTRA STEP 14.17 — SAVE BEHAVIOR
- Private template: `POST /settings/document-templates/designer/` updates the same record ID in place (`test_designer_get_selection_and_in_place_private_update` **PASS**).
- Global template: clones into `studio-u{user.id}-{category}-clone-{tpl.id}` and blocks cross-user edits with HTTP 403 (`test_designer_clones_global_and_blocks_cross_user_edit` **PASS**).
