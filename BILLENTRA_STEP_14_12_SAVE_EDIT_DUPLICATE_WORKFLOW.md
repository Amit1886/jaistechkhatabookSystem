# BILLENTRA STEP 14.12 — SAVE, EDIT & DUPLICATE WORKFLOW
- `save_studio` and `template_designer_view` both set `created_by=request.user` and `owner_user_id=request.user.id`, ensuring saved templates appear in `DocumentTemplateResolver.list_available()` for the owner while remaining isolated from other users.
