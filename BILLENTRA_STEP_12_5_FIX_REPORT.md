# BILLENTRA STEP 12.5 — FIX REPORT
- `templates/printer/_base_print.html` lines 202 and 213 updated to `{% firstof %}` so missing `refund_amount`, `order_number`, or `document_number` never raise `VariableDoesNotExist`.
- `printer_config/tests_step11_design_system.py`: Added `BasePrintTemplateFallbackTests` (2 tests).
