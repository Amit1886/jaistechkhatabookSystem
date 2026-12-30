# BILLENTRA STEP 14.14 — VALIDATION ROOT CAUSE
- `validate_layout_payload()` in `printer_config/services/layout_engine.py` (lines 90–101) requires `paper_size` (e.g. `"a4"`) and `elements` (a `list`).
- `test_designer_clones_global_and_blocks_cross_user_edit` previously sent `{"page_size": "A4", "sections": [...]}` instead of `{"paper_size": "a4", "elements": []}`, which `validate_layout_payload` rightly rejected with HTTP 400 (`"elements must be a list."`).
- Updated the test payload to match the real Designer UI schema without weakening validation.
