# BILLENTRA STEP 11.4 — SUBSCRIPTION ELIGIBILITY COMPARISON
- `Subscription(user=u, plan=plan, status='active', start_date=now, end_date=now+30d)` alone is insufficient when `plan` lacks the `PlanPermissions` / `PlanFeature` entitlement checked by `user_has_feature()`.
