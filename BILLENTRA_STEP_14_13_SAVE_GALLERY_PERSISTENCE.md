# BILLENTRA STEP 14.13 — SAVE & GALLERY PERSISTENCE
- `save_studio` and `template_designer_view` both set `created_by=request.user` and `owner_user_id=request.user.id` and update `UserPrintTemplate`.
