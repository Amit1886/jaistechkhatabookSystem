# BILLENTRA UNIVERSAL PRINT & DOWNLOAD REGRESSION REPORT

**Project:** JaisTech ERP / Billentra ERP  
**Date:** 2026-12-01  

## Verified Invariants
- Independent per-category template resolution (`invoice`, `order`, `receipt`) verified via `printer_config.tests_universal_templates`.
- Admin publishing adds new templates to authorized users' lists without overwriting existing user selections.
- Disabled/unpublished templates fall back safely to the category's system default without HTTP 500.
- UI routes `/settings/document-templates/`, `/admin/document-templates/`, and `/settings/print-settings/` verified.
