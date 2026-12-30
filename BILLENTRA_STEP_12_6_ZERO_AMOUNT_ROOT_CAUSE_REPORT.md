# BILLENTRA STEP 12.6 — ZERO AMOUNT ROOT CAUSE REPORT
- `{% firstof total_amount refund_amount "0.00" %}` in `templates/printer/_base_print.html` treats numeric `0` and `Decimal("0.00")` as falsy, causing a zero `total_amount` to fall through to `refund_amount` when both are present.
