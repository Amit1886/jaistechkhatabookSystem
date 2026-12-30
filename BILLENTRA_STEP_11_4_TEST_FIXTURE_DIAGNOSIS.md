# BILLENTRA STEP 11.4 — TEST FIXTURE DIAGNOSIS
- `StudioEndpointTests.test_authenticated_preview_and_save_isolation` used `Plan.objects.first() or Plan.objects.create(...)` without `PlanPermissions` / `PlanFeature` entitlement, causing `user_has_feature()` to return `False` and `feature_required` to redirect to `/billing/upgrade/`.
