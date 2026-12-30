# TASK 24873-R7 — UI & API Audit
- **Existing Routes**: `commerce:credit_note_print`, `commerce:debit_note_print`, `commerce:return_note_print` in `commerce/urls.py` (`L99-L101`) are currently 1-line stubs delegating to `download_invoice(request, note_id)`.
- **Missing**: List, Create, Edit, Detail, Post, and Cancel views/templates for all 4 modules.
