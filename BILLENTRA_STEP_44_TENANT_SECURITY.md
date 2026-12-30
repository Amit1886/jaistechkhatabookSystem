# BILLENTRA STEP 44 — TENANT SECURITY

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** PASS

- `admin` (`id=2`) requesting `/commerce/invoices/1/print/` (`owner_id=5`) returned **HTTP 404** (`admin_denied_404: true`).
- `UserPrintTemplate` and `PrinterConfig` remain isolated per `request.user`.
