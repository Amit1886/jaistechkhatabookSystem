# BILLENTRA STEP 11.3 — USER & COMPANY ISOLATION REPORT
- `printer_config/ui_views.py` scopes `UserPrintTemplate` queries and updates strictly to `user=request.user`.
- End-to-end `Client` save isolation test remains **FAIL** (`302 != 200`).
