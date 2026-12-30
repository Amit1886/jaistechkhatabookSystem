# BILLENTRA STEP 14.23 — HTTP 500 ROOT CAUSE
- `printer_config/ui_views.py` (`template_designer_view`, line 349): `UserPrintTemplate.objects.update_or_create(user=request.user, document_type=category, defaults={"template": tpl})` raised `UserPrintTemplate.MultipleObjectsReturned` (HTTP 500) whenever a user had >1 `UserPrintTemplate` row for `(user, document_type)` (since `unique_together` is `(user, document_type, template)`).
- WebSocket BFCache warning in Chrome DevTools is a separate browser back/forward cache notice and did not cause the POST HTTP 500.
