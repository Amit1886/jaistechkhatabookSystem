# BILLENTRA STEP 50 — PRINT SETTINGS REDESIGN

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** VERIFIED

- `/settings/print-settings/` (`printer_config/templates/printer_config/print_settings.html`) uses scoped `#printer-settings-form`, persists `include_logo` and `include_qr` per `request.user`, and reflects saved values on reload.
