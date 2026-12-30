# BILLENTRA BATCH 3 — STEP 13 SETTLEMENT REPORT

- **Service:** `khataapp/services/supplier_settlement_service.py`
  - `get_supplier_financial_summary`: Computes posted invoice totals, completed payments, posted advance adjustments (`SupplierAdvanceAdjustment`), advance refunds (`SupplierAdvanceRefund`), on-hold match count, and remaining payable from posted records only (excludes draft invoices).
  - `calculate_sales_based_settlement`: Distinguishes `STANDARD_PAYABLE_ONLY` vs `CONTRACTUAL_SALES_BASED`, excludes unsold stock (`ProductBatch.available_quantity`), and never fabricates a settlement percentage if none is provided.
  - `get_payment_hold_hindi_banner`: Returns beginner-friendly Hindi hold banner (`"यह भुगतान अभी रुका हुआ है।"`, `"कारण: माल और बिल का हिसाब नहीं मिला।"`, `"अगला काम: discrepancy resolve करके approval लें।"`).
- **Reused Infrastructure:** `AdvancedSupplierPaymentService` (`process_single_payment`, `process_split_payment`, `process_multiple_bill_allocation`, `approve_supplier_payment`).