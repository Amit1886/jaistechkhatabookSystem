# BILLENTRA STEP 14.7 — CATEGORY COLLISION AUDIT
- Because `PrintDocumentType` lacks a dedicated `estimate` / `quotation` member, sharing `order_slip` causes:
  1. Estimate templates (`ID=178`–`197`) and Order Slip templates to appear in the same `order_slip` gallery.
  2. Both workflows to share a single `UserPrintTemplate(user=..., document_type="order_slip")` selection.
