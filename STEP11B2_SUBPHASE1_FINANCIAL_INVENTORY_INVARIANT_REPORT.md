# STEP 11B-2 — SUBPHASE 1: FINANCIAL & INVENTORY INVARIANT REPORT

**Check Timestamp:** 2026-11-28 (Post-Final Edit & Verification)  
**Primary Database File:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\db.sqlite3`  
**Verification Script:** `C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\scratch\check_db_baseline.py`

---

## 1. Primary Database Integrity & Hash Verification

| Check | Result |
|---|---|
| `SHA-256` Before Subphase 1 | `e7c81490debc0029788615fe512ce8a2e331bef3dc06b8d0c6fda37113c7b64f` |
| `SHA-256` After Subphase 1 (Post-Tests & Browser Run) | `e7c81490debc0029788615fe512ce8a2e331bef3dc06b8d0c6fda37113c7b64f` |
| Match Status | **IDENTICAL (0 bytes modified on primary DB)** |
| SQLite `PRAGMA integrity_check` | `ok` |
| Django Schema / Migration Check (`makemigrations --check --dry-run`) | `No changes detected` (`0` migrations added) |

---

## 2. Ledger & Inventory Baseline Counts (Primary DB — Unchanged)

| Table | Before | After | Delta |
|---|---:|---:|---:|
| `ledger_ledgertransaction` | 592 | 592 | 0 |
| `ledger_ledgerentry` | 1240 | 1240 | 0 |
| `ledger_stockledger` | 185 | 185 | 0 |
| `ledger_journalvoucher` | 1 | 1 | 0 |
| `ledger_receipt` | 23 | 23 | 0 |
| `ledger_returnnote` | 0 | 0 | 0 |
| `ledger_stocktransfer` | 1 | 1 | 0 |
| `khataapp_supplierpayment` | 230 | 230 | 0 |
| `procurement_goods_receipt_notes` | 23 | 23 | 0 |
| `procurement_goods_receipt_items` | 42 | 42 | 0 |
| `procurement_product_batches` | 34 | 34 | 0 |
| `procurement_three_way_matches` | 5 | 5 | 0 |
| `procurement_match_discrepancies` | 3 | 3 | 0 |

---

## 3. Historical Voucher Non-Mutation Verification

Historical `LedgerTransaction` rows `805–811` (`owner_id=320`, `reference_type="procurement.PurchaseInvoice"`, `reference_no="INV-SUPP-MATCH-01"`, `total_debit=6000`, `total_credit=6000`) and historical `StockLedger` entries remain completely untouched and unmodified. Historical voucher reconciliation remains explicitly deferred to Phase 11B-2 Subphase 4.

---

## 4. Isolated Test DB Single-Ownership Accounting & Stock Invariants Verified

Verified programmatically across both the 12 Subphase 1 backend tests and the live Playwright browser test:
- Accepting an inspected GRN generates `+1 StockLedger (movement="in", reference_type="procurement.GoodsReceiptNote")` and `0 LedgerTransaction` rows.
- Rejecting a 0-accepted GRN generates `0 StockLedger` and `0 LedgerTransaction` rows.
- Approving a matched `PurchaseInvoice` generates `+1 LedgerTransaction (reference_type="procurement.PurchaseInvoice")` with balanced `total_debit == total_credit` and `0` new `StockLedger` rows.
- Saving a `commerce.Invoice` for any PO linked to a tenant-owned `GoodsReceiptNote`, `PurchaseInvoice`, or `PurchaseDraft` skips duplicate posting via `post_invoice()`.
- Standalone legacy `commerce` `PURCHASE` orders and `SALE` invoices retain unchanged GL + Stock behavior.
