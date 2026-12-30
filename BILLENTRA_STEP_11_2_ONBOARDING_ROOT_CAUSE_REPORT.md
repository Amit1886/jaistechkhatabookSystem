# BILLENTRA STEP 11.2 — ONBOARDING ROOT CAUSE REPORT
- Exact 302 redirect destination for a newly created user without an active subscription: `/billing/upgrade/` (verified via `StudioEndpointTests.test_unsubscribed_user_redirected_to_billing_upgrade` — **PASS**).
- `Subscription.start_date` and `end_date` are `DateTimeField`s requiring `timezone.now()`.
