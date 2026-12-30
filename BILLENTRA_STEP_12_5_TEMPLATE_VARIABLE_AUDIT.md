# BILLENTRA STEP 12.5 — TEMPLATE VARIABLE AUDIT
Scanned `templates/printer/*.html` for `|default:<var>`:
- Fixed in `templates/printer/_base_print.html`:
  - Line 202: `{% firstof order_number document_number "-" %}`
  - Line 213: `{% firstof total_amount refund_amount "0.00" %}`
- Other templates (`retail_invoice.html`, `pos_invoice.html`, `wholesale_invoice.html`, `credit_invoice.html`, `return_bill.html`, `purchase_voucher.html`, `sales_voucher.html`) only use `item.*` inside item loops or `return_against` in return bills.
