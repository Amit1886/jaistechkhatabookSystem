# BILLENTRA STEP 12.2 — ROOT CAUSE REPORT
- `printer_config/tests_universal_templates.py` created `PrintTemplate` records without `slug=...`, causing all of them to default to `slug=""` and fail with `UNIQUE constraint failed: printer_config_printtemplate.slug` on the second `create()` (`self.ord_b` in `setUp()`).
- Fixed by assigning distinct deterministic slugs (`ut-inv-a`, `ut-ord-b`, `ut-rec-c`, `ut-inv-z`, `ut-priv-a`, `ut-disabled`) without altering production uniqueness constraints.
