# BILLENTRA STEP 5 — UNIVERSAL TEMPLATE INTEGRATION REPORT

- **Status:** `INTEGRATED` (`commerce/views.py:invoice_print`) / `CONDITIONALLY READY`
- **Integrated:** `commerce/views.py` (`invoice_print` now resolves `PrintDocumentType.INVOICE` via `DocumentTemplateResolver.resolve`).
- **Pending:** `ledger/views.py` (`universal_receipt`), `accounts/views.py` (`party_ledger_pdf`).
