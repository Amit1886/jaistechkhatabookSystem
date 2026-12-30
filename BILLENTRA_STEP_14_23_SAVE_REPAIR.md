# BILLENTRA STEP 14.23 — SAVE REPAIR
- `printer_config/ui_views.py` (`template_designer_view`): Replaced `update_or_create(user=request.user, document_type=category, ...)` with:
  1. `UserPrintTemplate.objects.filter(user=request.user, document_type=category).update(is_default=False)`
  2. `UserPrintTemplate.objects.update_or_create(user=request.user, document_type=category, template=tpl, defaults={"is_default": True})`
- Verified via `test_designer_save_when_user_has_multiple_templates_for_category` (**PASS**, HTTP 200).
