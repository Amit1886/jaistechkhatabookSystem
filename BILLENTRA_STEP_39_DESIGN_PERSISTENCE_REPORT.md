# BILLENTRA STEP 39 — DESIGN PERSISTENCE REPORT

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** PASS

- `template_designer_view` (`POST /settings/template-designer/`) now persists Studio designs to `PrintTemplate` (`slug="studio-u<user_id>-<category>"`, `json_config`) and links them to `UserPrintTemplate(user=request.user, document_type=category)`.
- `GET /settings/template-designer/` loads `saved_designs_json` from `UserPrintTemplate` for `request.user` and restores the exact saved layout on page load and category switch.
- Verified: `save_status: 200`, `save_ok: true`, `tpl_exists_in_db: true`.
