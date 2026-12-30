# BILLENTRA STEP 35 — TEMPLATE PREFERENCE PERSISTENCE

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** PASS

## Summary

- `/settings/document-templates/` renders 16 category `<select>` controls scoped to `request.user` (`UserPrintTemplate`).
- Tenant isolation is preserved: `Invoice #1` (`INV-DEMO-001`) remains owned by `user id=5` and inaccessible to `admin` (`id=2`).
