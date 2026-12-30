# BILLENTRA STEP 12.5 — ROOT CAUSE REPORT
- `templates/printer/_base_print.html` line 213 used `{{ total_amount|default:refund_amount|default:'0.00' }}` and line 202 used `{{ order_number|default:document_number|default:'-' }}`.
- Django resolves filter arguments even when the primary variable is present, raising `VariableDoesNotExist: Failed lookup for key [refund_amount]` when `refund_amount` is absent from the preview context.
