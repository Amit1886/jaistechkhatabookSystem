# BILLENTRA STEP 11.5 — PLAN ENTITLEMENT ROOT CAUSE
- `billing/services.py` (`user_has_feature`, line 285) checks `UserFeatureOverride` and `get_effective_plan(user)` -> `PlanFeature` / `PlanPermissions`.
- The previous test `Plan` lacked `PlanPermissions` and `PlanFeature` records, causing `feature_required` to redirect to `/billing/upgrade/`.
