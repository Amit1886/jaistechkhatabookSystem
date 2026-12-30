# BILLENTRA STEP 36 — USER SETTINGS ISOLATION

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** PASS

- `PrinterConfig` queries in `invoice_print` and `print_settings_view` are strictly scoped to `user=request.user`.
- `Invoice #1` (`owner_id=5`) remains isolated from `admin` (`id=2`).
- Temporary `PrinterConfig` test records created during Step 36 verification were deleted and original `is_default` flags were restored; no historical financial records were mutated.
