# STEP 11B-2 — ACCEPTANCE TEST PLAN

**Project:** JaisTech ERP / Billentra  
**Phase Target:** Phase 11B-2 Implementation (Executed ONLY After User Approval)  
**Test DB Isolation:** `%TEMP%\billentra-isolated-tests\django-test-phase11b2.sqlite3` (`--settings=khatapro.test_settings`)  

---

## 1. Required Automated Test Suite (`procurement/tests_step11b2_posting.py`)

### 1.1 Ownership & Anti-Duplication Tests
1. **`test_single_purchase_gl_owner_purchase_invoice_only`**: Running `accept_grn` -> `perform_match` -> `approve_and_post_financials` creates **0** GL rows during GRN acceptance and **1** `LedgerTransaction(reference_type='procurement.PurchaseInvoice')` on approval.
2. **`test_commerce_invoice_on_grn_governed_po_skips_duplicate_gl_and_stock`**: Creating a `commerce.Invoice` on a PO that already has a `GoodsReceiptNote` or `PurchaseInvoice` does **not** post a second `PURCHASE_INVOICE` voucher or a second `StockLedger(IN)`.
3. **`test_legacy_standalone_commerce_purchase_without_step11_still_posts`**: A standalone `Order(PURCHASE) + Invoice` with zero GRN / `PurchaseInvoice` / `PurchaseDraft` continues posting via `post_invoice` cleanly.
4. **`test_automation_approve_purchase_draft_no_dual_gl_stock`**: `approve_purchase_draft()` creates an active draft/pending `PurchaseInvoice` cleanly without emitting duplicate `commerce.Invoice` GL + `PurchaseInvoice` GL.

### 1.2 Multi-Rate GST, Discount, Freight & Round-Off GL Tests
5. **`test_multi_rate_gst_buckets_and_balanced_gl`**: Multi-line bill with `5%` and `18%` GST posts separate `INPUT_GST_5` and `INPUT_GST_18` debits, `DR PURCHASE`, `CR PARTY`, and `sum(debit) == sum(credit) == invoice_total`.
6. **`test_gst_inclusive_freight_and_roundoff_gl_entries`**: GST-inclusive line + item/header discount + freight + `₹0.40` round-off balances cleanly (`Unbalanced GL lines` never triggered).
7. **`test_closed_financial_period_blocks_posting_atomically`**: Posting into a `CLOSED` `FinancialPeriod` raises error and rolls back `match.is_posted`, `invoice.status`, and `LedgerTransaction` completely (0 partial/orphaned rows).

### 1.3 Stock IN, Batch & Sync Invariants
8. **`test_grn_accept_syncs_stockledger_batch_stock_and_product`**: `accept_grn` increments `StockLedger(IN)`, `ProductBatch.available_quantity`, `commerce.Stock.quantity`, and `commerce.Product.stock` identically for accepted qty only (excludes rejected/damaged/hold).
9. **`test_grn_accept_idempotent_on_repeat_call`**: Calling `accept_grn` twice creates only **1** `StockLedger(IN)` set and increments `Stock`/`ProductBatch` **once**.

### 1.4 Idempotency, Concurrency & Immutability Tests
10. **`test_post_financials_repeat_call_idempotent`**: Calling `approve_and_post_financials` twice returns the same `LedgerTransaction` with zero duplicate entries.
11. **`test_concurrent_post_financials_threads_no_duplicate_gl`**: Two threads invoking `approve_and_post_financials` simultaneously result in exactly **1** `LedgerTransaction` and **0** corrupted state.
12. **`test_concurrent_accept_grn_threads_no_double_stock`**: Two threads calling `accept_grn` simultaneously increment `Stock`, `ProductBatch`, and `StockLedger` strictly **once**.
13. **`test_two_matches_same_purchase_invoice_blocked`**: Re-running `perform_match` on a posted `PurchaseInvoice` raises `ValidationError`.
14. **`test_delete_and_edit_blocked_on_posted_purchase_invoice_and_grn`**: `.delete()` on posted `PurchaseInvoice`, `ThreeWayMatch(is_posted=True)`, `GoodsReceiptNote(is_stock_posted=True)`, or posted `PurchaseItem` fails loudly cleanly, and editing monetary/qty fields after posting raises `ValidationError`.
15. **`test_advance_posting_single_gl_write`**: Creating supplier advance triggers GL posting cleanly without duplicate voucher rows.

### 1.5 Historical Voucher Read-Only Reconciliation & Regression
16. **`test_audit_procurement_gl_reconciliation_command_readonly`**: Running diagnostic command reports `TXN 805–810` (`₹36,000`) and orphaned GRN stock entries without mutating any DB row (`before == after`).
17. **Regression Suites:** Existing 31 `procurement.tests_step11b1_matching` + 21 Phase 11A / GAP1-2 security tests + Playwright live browser double-submit / GL-post UI verification (`Desktop/Tablet/Mobile`, zero console/5xx errors, primary `db.sqlite3` SHA-256 unchanged).
