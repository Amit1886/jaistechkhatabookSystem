# BILLENTRA STEP 14.6 — CATEGORY FORENSICS
- `PrintDocumentType` in `printer_config/models.py` defines 15 canonical members (`INVOICE`, `CASH_MEMO`, `RECEIPT`, `VOUCHER`, `ORDER_SLIP`, `PURCHASE_BILL`, `SALES_BILL`, `TRANSPORT_RECEIPT`, `DELIVERY_CHALLAN`, `E_WAY_BILL`, `RETURN_INVOICE`, `PAYMENT_RECEIPT`, `CREDIT_NOTE`, `DEBIT_NOTE`, `REPORT_LAYOUT`).
- No separate `ESTIMATE` or `QUOTATION` enum member exists; `PrintDocumentType.ORDER_SLIP` was used without inventing a new enum.
