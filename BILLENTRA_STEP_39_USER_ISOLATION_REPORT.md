# BILLENTRA STEP 39 — USER ISOLATION REPORT

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** PASS

- Studio designs are scoped per `request.user` (`slug="studio-u<user_id>-<category>"` and `UserPrintTemplate.user=request.user`).
- `admin` (`id=2`) requesting `/commerce/invoices/1/print/` (`owner_id=5`) returned **HTTP 404**.
