# BILLENTRA STEP 35 — PRINT SETTINGS SAVE BUTTON FIX

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** FIXED & VERIFIED

## Root Cause

1. In `printer_config/templates/printer_config/print_settings.html`, the Print Settings `<form>` had no `id` or `data-testid`, causing generic `button[type="submit"].first` selectors to hit an earlier submit button in `base.html`.
2. Both `include_logo` and `include_qr` checkboxes in `print_settings.html` were hardcoded with `checked`, so saved `False` values were not reflected on reload.

## Fix Applied

- `printer_config/ui_views.py` (`print_settings_view`): Added `default_config = configs.filter(is_default=True).first() or configs.first()` to the template context.
- `printer_config/templates/printer_config/print_settings.html`:
  - Added `id="printer-settings-form" data-testid="print-settings-form"` to `<form>`.
  - Added `id="save-print-settings-btn" data-testid="save-print-settings-btn"` to the Save `<button type="submit">`.
  - Updated `include_logo` and `include_qr` checkboxes to render `checked` conditionally from `default_config`.
