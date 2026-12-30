# BILLENTRA STEP 14.1 — PLAN LOCK REPORT
- `billing/services.py` (`user_has_feature`) and `billing/permissions.py` (`feature_required`) enforce plan entitlements server-side, redirecting unsubscribed users to `/billing/upgrade/` (`test_unsubscribed_user_redirected_to_billing_upgrade` PASS).
- Seeded templates carry `access_tier` (`free` / `premium`) in `json_config`.
