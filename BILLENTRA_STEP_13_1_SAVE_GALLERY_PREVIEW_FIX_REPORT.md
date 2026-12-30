# BILLENTRA STEP 13.1 — SAVE, GALLERY & PREVIEW FIX REPORT
- `printer_config/ui_views.py`: `save_studio` sets `created_by=request.user` on user-owned custom templates and updates `UserPrintTemplate` per `(request.user, doc_type)`.
- `printer_config/tests_step11_design_system.py`: Verified `u1_pref.template` appears in `DocumentTemplateResolver.list_available(document_category=PrintDocumentType.INVOICE, user=u1)` and is excluded from `u2`'s `list_available()`.
