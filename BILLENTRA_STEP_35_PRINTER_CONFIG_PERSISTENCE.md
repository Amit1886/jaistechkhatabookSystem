# BILLENTRA STEP 35 — PRINTER CONFIG PERSISTENCE

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** PASS

## Playwright E2E Persistence Results (`http://127.0.0.1:18082/settings/print-settings/`)

Using scoped selector `form#printer-settings-form button[type='submit']` as `admin`:

- `form_visible`: `true`
- `save_btn_visible`: `true`
- `initial_logo`: `true`
- `logo_after_off_reload`: `false`
- `logo_after_on_reload`: `true`
- `initial_qr`: `true`
- `qr_after_off_reload`: `false`
- `qr_after_on_reload`: `true`

Both `include_logo` and `include_qr` ON/OFF transitions persist in `PrinterConfig` and render accurately after page reload.
