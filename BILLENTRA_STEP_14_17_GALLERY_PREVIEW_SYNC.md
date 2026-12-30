# BILLENTRA STEP 14.17 — GALLERY & PREVIEW SYNC
- `save_studio` and `template_designer_view` both set `created_by=request.user` and `owner_user_id=request.user.id` and update `UserPrintTemplate`.
- Host browser UAT at `http://127.0.0.1:8080/` is **BLOCKED (Sandbox)**.
