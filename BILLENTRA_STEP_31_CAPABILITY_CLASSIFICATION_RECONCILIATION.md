# BILLENTRA STEP 31 — CAPABILITY CLASSIFICATION RECONCILIATION

- **Self-Checkout (`selfcheckout.order_receipt`) & Vendor PO (`vendors.purchase_order`):**
  - Their HTTP routes (`selfcheckout_receipt_print`, `purchase_order_print`) return `HttpResponse(html)` (`HTML_ONLY` route).
  - Step 30 additionally verified that their underlying templates (`printer/payment_receipt.html`, `printer/purchase_voucher.html`) render valid `%PDF-` bytes via `render_to_pdf_bytes` (`3,011` and `3,268` bytes).
  - Route classification remains **`HTML_ONLY`** until a `?format=pdf` branch is added to those two views.
