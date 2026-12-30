# BILLENTRA STEP 12.3 — FIX REPORT
- Updated `printer_config/tests_universal_templates.py` (`setUp`) to attach `Plan`, `PlanPermissions`, `sync_feature_registry()`, `PlanFeature(is_enabled=True)`, and an active `Subscription` (`timezone.now()` to `+30 days`) to `self.user_a`.
- Preserved all existing test assertions, deterministic slugs, and security/billing guards.
