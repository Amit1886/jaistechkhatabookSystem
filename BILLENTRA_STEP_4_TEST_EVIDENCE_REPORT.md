# BILLENTRA STEP 4 — TEST EVIDENCE REPORT

- **Status:** **CONDITIONALLY READY**
- **Blocker:** `manage.py test` with `khatapro.test_settings` is blocked by `TestSafetyViolation: Unsafe provider credential is present in test mode: RAZORPAY_KEY_SECRET` (loaded from `.env`).
- **Next Action:** Run `printer_config.tests_universal_templates` in a clean CI environment without `RAZORPAY_KEY_SECRET` in `.env`, and wire `DocumentTemplateResolver` into `commerce/views.py`, `ledger/views.py`, and `accounts/views.py`.
