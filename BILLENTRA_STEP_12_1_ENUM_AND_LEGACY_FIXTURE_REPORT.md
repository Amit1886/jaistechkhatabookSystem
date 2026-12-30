# BILLENTRA STEP 12.1 — ENUM AND LEGACY FIXTURE REPORT
- `PrintDocumentType` in `printer_config/models.py` defines `ORDER_SLIP = "order_slip", "Order Slip"` (not `ORDER`).
- Updated `printer_config/tests_universal_templates.py` to use `PrintDocumentType.ORDER_SLIP`.
- Remaining legacy issue in `tests_universal_templates.py`: `PrintTemplate.objects.create(...)` without `slug=` hits `UNIQUE constraint failed: printer_config_printtemplate.slug`.
