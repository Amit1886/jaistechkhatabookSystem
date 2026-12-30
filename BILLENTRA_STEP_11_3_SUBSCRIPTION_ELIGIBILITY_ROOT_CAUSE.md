# BILLENTRA STEP 11.3 — SUBSCRIPTION ELIGIBILITY ROOT CAUSE
- Updated `Subscription.start_date` and `end_date` in `printer_config/tests_step11_design_system.py` to use `timezone.now()` and `timezone.now() + timedelta(days=30)`.
- `StudioEndpointTests.test_authenticated_preview_and_save_isolation` still returned `302 != 200`, indicating an additional eligibility/middleware condition beyond `Subscription` dates.
