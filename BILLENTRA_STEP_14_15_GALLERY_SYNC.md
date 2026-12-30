# BILLENTRA STEP 14.15 — GALLERY SYNC
- `save_studio` and `template_designer_view` both set `created_by=request.user` and `owner_user_id=request.user.id` and update `UserPrintTemplate` per `(request.user, category)`, keeping Gallery and Designer synchronized.
