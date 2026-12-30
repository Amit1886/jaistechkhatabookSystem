# BILLENTRA STEP 14.7 — DOCUMENT TYPE FORENSICS
- `PrintDocumentType` (`printer_config/models.py`) currently defines 15 members: `invoice`, `cash_memo`, `receipt`, `voucher`, `order_slip`, `purchase_bill`, `sales_bill`, `transport_receipt`, `delivery_challan`, `e_way_bill`, `return_invoice`, `payment_receipt`, `credit_note`, `debit_note`, `report_layout`.
- Business-wise, **Estimate / Quotation** (pre-sale price quote with validity date, no inventory/ledger impact) and **Order Slip** (confirmed order fulfillment slip) are distinct business documents.
