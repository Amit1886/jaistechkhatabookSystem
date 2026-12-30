# TASK 24873-R9 — Credit Note Print & PDF Engine

## 1. Print & PDF Integration
- Replaced the `download_invoice` stub in `commerce.views.credit_note_print`.
- Renders `commerce/credit_note_print.html` with `CREDIT NOTE` heading, number, status, date, invoice reference, party, reason, base amount, tax, and net credit.
- Supports `?paper=a4`, `?paper=a5`, and `?paper=80mm`.
- Supports `?format=pdf` via `xhtml2pdf.pisa`, returning `application/pdf` with `%PDF-` signature and `Content-Disposition: attachment; filename="credit_note_<id>.pdf"`.
