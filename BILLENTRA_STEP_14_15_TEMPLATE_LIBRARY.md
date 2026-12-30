# BILLENTRA STEP 14.15 — TEMPLATE LIBRARY
- `template_designer_view` GET loads `DocumentTemplateResolver.list_available(document_category=selected_category, user=request.user)` so all eligible global and user-owned templates are available in the Designer.
- Disabled templates and other users' private templates are excluded.
