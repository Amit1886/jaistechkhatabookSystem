# TASK 24873-R13 — Frontend & Print Audit

- All four modules (`credit_note`, `debit_note`, `sales_return`, `purchase_return`) have dedicated list, create, detail, and print templates under `commerce/templates/commerce/`.
- All four `*_print` views support `?paper=a4|a5|80mm` and `?format=pdf` (`xhtml2pdf.pisa`, `application/pdf`, `%PDF-`).
- Status: **PASS**.
