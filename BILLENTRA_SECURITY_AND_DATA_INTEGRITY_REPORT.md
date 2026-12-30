# BILLENTRA — SECURITY AND DATA INTEGRITY REPORT

**Branch:** `phase2-design-production` | **HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`

- **Super Advanced Mode:** Gated in `smart_page_header.html` to `request.user.is_staff or request.user.is_superuser or allow_super_advanced`.
- **OCR Accounting Safety:** OCR output is never auto-posted; requires explicit user confirmation. Invalid extensions (`.exe`) and >15 MB files are rejected.
- **Tenant Isolation:** Cross-tenant `supplier_edit` verified returning `404`.
- **Print Safety:** Print actions are read-only and never mutate accounting/stock data.
