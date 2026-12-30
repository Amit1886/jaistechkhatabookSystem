# BILLENTRA STEP 12.6 — FIX REPORT
- `templates/printer/_base_print.html` line 213 updated to:
  `{% if total_amount is not None and total_amount != "" %}{{ total_amount }}{% elif refund_amount is not None and refund_amount != "" %}{{ refund_amount }}{% else %}0.00{% endif %}`
- Preserves `0` and `Decimal("0.00")` for `total_amount`, uses `refund_amount` only when `total_amount` is missing/`None`/`""`, and never raises `VariableDoesNotExist`.
