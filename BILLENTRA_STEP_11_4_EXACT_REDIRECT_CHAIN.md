# BILLENTRA STEP 11.4 — EXACT REDIRECT CHAIN
- Request: `GET /settings/document-templates/?preview=1` (authenticated `diag_u1` with active `Subscription` on `Plan.objects.first()`).
- Redirect chain (`follow=True`): `[('/billing/upgrade/', 302), ('/billing/choose-plan/', 302)]` -> Final status `200`.
