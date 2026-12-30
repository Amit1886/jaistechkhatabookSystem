# BILLENTRA STEP 12.1 — PREVIEW DATE CONTEXT ROOT CAUSE
- `templates/printer/_base_print.html` line 206 used `{{ document_date|default:date|default:'-' }}`, which raised `VariableDoesNotExist: Failed lookup for key [date]` when `date` was absent.
- Replaced with `{% firstof document_date date "-" %}` and added `"document_date": format_locale_date(timezone.localdate(), locale_profile["code"])` to `?preview=1` in `printer_config/ui_views.py` (preserving real document dates).
