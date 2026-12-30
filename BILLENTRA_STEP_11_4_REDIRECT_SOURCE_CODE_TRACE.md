# BILLENTRA STEP 11.4 — REDIRECT SOURCE CODE TRACE
- `billing/permissions.py` lines 8–19: `feature_required(feature_key, redirect_url="/billing/upgrade/")` calls `billing.services.user_has_feature(request.user, feature_key)` and returns `redirect("/billing/upgrade/")` when false.
- `billing/views.py` lines 1320 & 2213: `/billing/upgrade/` redirects to `/billing/choose-plan/`.
