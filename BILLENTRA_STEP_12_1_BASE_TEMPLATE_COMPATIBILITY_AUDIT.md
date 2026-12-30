# BILLENTRA STEP 12.1 — BASE TEMPLATE COMPATIBILITY AUDIT
- `templates/printer/_base_print.html` line 206 updated to `{% firstof document_date date "-" %}`.
- Missing optional dates no longer raise `VariableDoesNotExist`.
