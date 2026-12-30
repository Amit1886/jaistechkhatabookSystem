# BILLENTRA STEP 12.2 — REGRESSION TEST REPORT
- `printer_config.tests_universal_templates`: **4/5 PASSED, 1 FAIL** (`test_renderer_and_ui_routes`: `302 != 200` for unsubscribed `self.user_a` redirected to `/billing/upgrade/`).
- `printer_config.tests_step11_design_system`: **5/5 PASSED**.
- `python manage.py check`: **PASS** (`System check identified no issues (0 silenced).`)
- `python manage.py makemigrations --check --dry-run`: **PASS** (`No changes detected`)
- `python manage.py audit_document_integrations`: **9/9 INTEGRATED** (`PENDING_INTEGRATION=0`).
