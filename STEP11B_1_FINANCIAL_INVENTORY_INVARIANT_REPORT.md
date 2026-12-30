# STEP 11B-1 — FINANCIAL & INVENTORY INVARIANT REPORT

**Project:** JaisTech ERP / Billentra  
**Verification Script:** Read-only SQLite audit against primary `db.sqlite3`  

---

## 1. Primary Database Integrity & Hash Continuity

| Metric | Baseline (Pre-11B-1) | Current (Post-11B-1) | Status |
| :--- | :--- | :--- | :--- |
| Primary DB File (`db.sqlite3`) SHA-256 | `e7c81490debc0029788615fe512ce8a2e331bef3dc06b8d0c6fda37113c7b64f` | `e7c81490debc0029788615fe512ce8a2e331bef3dc06b8d0c6fda37113c7b64f` | UNCHANGED |
| SQLite `PRAGMA integrity_check` | `ok` | `ok` | PASS |
| Pending Django Migrations (`makemigrations --check --dry-run`) | `No changes detected` | `No changes detected` | PASS (0 migrations) |

---

## 2. Financial, Procurement & Inventory Baseline Counts

| Table | Baseline Count | Post-11B-1 Count | Drift |
| :--- | :---: | :---: | :---: |
| `ledger_ledgertransaction` | 592 | 592 | 0 |
| `ledger_ledgerentry` | 1,240 | 1,240 | 0 |
| `ledger_stockledger` | 185 | 185 | 0 |
| `ledger_returnnote` | 0 | 0 | 0 |
| `procurement_goods_receipt_notes` | 23 | 23 | 0 |
| `procurement_goods_receipt_items` | 42 | 42 | 0 |
| `procurement_product_batches` | 34 | 34 | 0 |
| `procurement_three_way_matches` | 5 | 5 | 0 |
| `procurement_match_discrepancies` | 3 | 3 | 0 |
| `khataapp_supplierpayment` | 230 | 230 | 0 |

---

## 3. Historical Voucher & Runtime Non-Mutation Verification

- **`TXN 805–811` Inspection (`ledger_ledgertransaction`):** All 7 historical `INV-SUPP-MATCH-01` vouchers remain verbatim (`total_debit = 6000`, `total_credit = 6000` each; total `₹42,000`, untouched `updated_at` timestamps).
- **Test-Level Side-Effect Assertions:** `Step11B1MatchingCalculationTests` explicitly asserts before/after row-count invariance on `LedgerTransaction`, `StockLedger`, `SupplierPayment`, and `ReturnNote` during `ThreeWayMatchingService.perform_match(...)` execution.
