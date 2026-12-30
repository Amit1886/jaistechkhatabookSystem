# BILLENTRA STEP 12.3 — REDIRECT ROOT CAUSE REPORT
- `test_renderer_and_ui_routes` in `printer_config/tests_universal_templates.py` failed with `302 != 200` because `self.user_a` had no active `Subscription` / `PlanFeature` entitlement, causing `billing.permissions.feature_required` to redirect to `/billing/upgrade/`.
- Production billing and permission logic was not modified.
