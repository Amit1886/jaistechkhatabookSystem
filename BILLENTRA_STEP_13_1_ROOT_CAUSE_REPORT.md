# BILLENTRA STEP 13.1 — ROOT CAUSE REPORT
- `save_studio` in `printer_config/ui_views.py` created user-owned `PrintTemplate` records (`studio-u{id}-{doc_type}-custom`) without setting `created_by=request.user`, which could prevent `DocumentTemplateResolver.list_available()` from including the saved custom template in the user's gallery.
- Fixed by setting `"created_by": request.user` on `target_tpl` in `save_studio`.
