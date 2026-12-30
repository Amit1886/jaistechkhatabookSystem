# PHASE 11B-2 SUBPHASE 2 — FINANCIAL & INVENTORY INVARIANT REPORT

**Status:** VERIFIED ON ISOLATED TEST DB; PRIMARY DB UNCHANGED

## Primary Database Safety Verification
- **SHA-256:** `4c7d3fc6c7263068a145c361765acfffc7f9a9c6be5926f100b4030055ac59cd`
- **`PRAGMA integrity_check`:** `ok`
- **Baseline counts:**
  - `ledger_ledgertransaction = 592`
  - `ledger_ledgerentry = 1240`
  - `ledger_stockledger = 185`
  - `khataapp_supplierpayment = 230`
  - `procurement_goods_receipt_notes = 23`
  - `procurement_three_way_matches = 5`
- **Historical vouchers (805–811):** Untouched. Zero historical data mutations performed.

## Invariants Enforced by Subphase 2
1. **Single Stock IN per GRN:** `StockLedger(reference_type="procurement.GoodsReceiptNote", reference_id=grn.id)` count == 1 even under repeat or concurrent `accept_grn` calls.
2. **Single GL Voucher per PurchaseInvoice:** `LedgerTransaction(reference_type="procurement.PurchaseInvoice", reference_id=inv.id)` count == 1 even under repeat `approve_and_post_financials` calls.
3. **Atomic GL + Stock Rollback:** Failure in `sync_stock_ledger` inside `post_invoice` rolls back `LedgerTransaction` creation.
4. **Unique GL Voucher per Partial Advance Refund:** Each `SupplierAdvanceRefund` gets its own `reference_id=refund_record.id` and `LedgerTransaction` (`khataapp.SupplierPaymentRefund`).
5. **Posted Record Immutability:** `pre_save` and `pre_delete` block edits/deletes on posted GRN/Match/Invoice records.
