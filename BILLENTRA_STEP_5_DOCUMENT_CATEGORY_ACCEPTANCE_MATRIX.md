# BILLENTRA STEP 5 — DOCUMENT CATEGORY ACCEPTANCE MATRIX

| Category | Status | Notes |
|---|---|---|
| Invoice | `INTEGRATED` | `invoice_print` wired to `DocumentTemplateResolver` (`PrintDocumentType.INVOICE`) |
| Order | `IMPLEMENTED` | `DocumentTemplateResolver` + `tests_universal_templates.py` |
| Receipt | `IMPLEMENTED` | `DocumentTemplateResolver` + `tests_universal_templates.py` |
| Quotation / Expense / Reports | `IMPLEMENTED` | Available in `/settings/document-templates/` & `/settings/document-templates/designer/` |
