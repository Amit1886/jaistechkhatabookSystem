# BILLENTRA STEP 11.5 — TEST FIXTURE CORRECTION
- Updated `printer_config/tests_step11_design_system.py` to create `Plan(name="Step11 Enterprise", price=999)`, `PlanPermissions.objects.get_or_create(plan=plan)`, `sync_feature_registry()`, and `PlanFeature.objects.update_or_create(plan=plan, feature=feat, defaults={"is_enabled": True})`.
- Production billing and permission logic was **not** modified.
