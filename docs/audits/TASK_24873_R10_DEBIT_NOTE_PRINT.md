# TASK 24873-R10 — Debit Note Print & PDF Engine

## 1. Print & PDF Integration
- Replaced the `download_invoice` stub in `commerce.views.debit_note_print`.
- Renders `commerce/debit_note_print.html` with `DEBIT NOTE` heading, number, status, date, order reference, supplier/party, reason, base amount, tax, and net debit.
- Supports `?paper=a4`, `?paper=a5`, and `?paper=80mm`.
- Supports `?format=pdf` via `xhtml2pdf.pisa`, returning `application/pdf` with `%PDF-` signature and `Content-Disposition: attachment; filename="debit_note_<id>.pdf"`.
