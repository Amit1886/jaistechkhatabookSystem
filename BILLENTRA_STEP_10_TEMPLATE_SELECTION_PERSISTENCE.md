# BILLENTRA STEP 10 — TEMPLATE SELECTION PERSISTENCE
- `save_studio` POST action in `printer_config/ui_views.py` persists `UserPrintTemplate` per `(user, document_type)` without mutating global/admin templates or other users' selections.
- Unsaved-changes badge and `beforeunload` warning implemented in `document_templates_settings.html`.
