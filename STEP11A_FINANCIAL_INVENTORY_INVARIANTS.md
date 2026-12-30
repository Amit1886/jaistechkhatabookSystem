# STEP 11A — FINANCIAL & INVENTORY INVARIANTS REPORT

**Project:** JaisTech ERP / Billentra  
**Phase:** 11A — Tenant Security, Permission Alignment & Inspection API Foundation  
**Primary Database Audited:** `db.sqlite3`  
**Isolated Test Database Used:** `C:\Users\hp\AppData\Local\Temp\billentra-isolated-tests\django-test-phase11a.sqlite3` (`khatapro.test_settings` fail-closed guard verified)

---

## 1. Before / After Primary Database Row Counts (`db.sqlite3`)

All tests executed exclusively under `khatapro.test_settings`, which blocks any execution matching the live `db.sqlite3` path. Counts below were queried directly from `db.sqlite3` before Phase 11A implementation and after Phase 11A completion:

| Domain | SQLite Table | Baseline Count (Before 11A) | Post-Implementation Count (After 11A) | Delta | Status |
|---|---|---|---|---|---|
| **Supplier Invoices** | `purchase_invoices` | `5` | `5` | `0` | **UNCHANGED** |
| **Supplier Invoice Lines** | `purchase_items` | `5` | `5` | `0` | **UNCHANGED** |
| **3-Way Matches** | `procurement_three_way_matches` | `5` | `5` | `0` | **UNCHANGED** |
| **Goods Receipts (GRN)** | `procurement_goods_receipt_notes` | `23` | `23` | `0` | **UNCHANGED** |
| **Product Batches** | `procurement_product_batches` | `34` | `34` | `0` | **UNCHANGED** |
| **Orders (PO + SO)** | `commerce_order` | `382` | `382` | `0` | **UNCHANGED** |
| **Invoices (Commerce)** | `commerce_invoice` | `149` | `149` | `0` | **UNCHANGED** |
| **Commerce Payments** | `commerce_payment` | `155` | `155` | `0` | **UNCHANGED** |
| **Parties (Supplier/Cust)** | `khataapp_party` | `246` | `246` | `0` | **UNCHANGED** |
| **Supplier Payments** | `khataapp_supplierpayment` | `230` | `230` | `0` | **UNCHANGED** |
| **GL Vouchers** | `ledger_ledgertransaction` | `592` | `592` | `0` | **UNCHANGED** |
| **GL Voucher Lines** | `ledger_ledgerentry` | `1240` | `1240` | `0` | **UNCHANGED** |
| **Stock Movements** | `ledger_stockledger` | `185` | `185` | `0` | **UNCHANGED** |

---

## 2. Database Integrity, Hash & Schema Verification

| Check | Command / Verification | Observed Output | Status |
|---|---|---|---|
| **SQLite Integrity Check** | `python -c "import sqlite3; c=sqlite3.connect('db.sqlite3'); print(c.execute('PRAGMA integrity_check').fetchone()[0])"` | `ok` | **PASS** |
| **Primary DB SHA-256 (Post-11A Verified)** | `hashlib.sha256(open('db.sqlite3','rb').read()).hexdigest()` | `e7c81490debc0029788615fe512ce8a2e331bef3dc06b8d0c6fda37113c7b64f` *(Pre-run SHA-256 was not separately recorded; all 13 business table counts confirm zero writes)* | **RECORDED** |
| **Django Schema / Migration Check** | `.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=khatapro.test_settings` | `No changes detected` (Exit Code `0`) | **PASS** |
| **Test DB Live-Guard** | `khatapro/test_settings.py` lines 26–33 | Isolated DB path `AppData\Local\Temp\billentra-isolated-tests\django-test-phase11a.sqlite3` cleanly separated from `db.sqlite3` | **PASS** |

---

## 3. Functional Accounting & Inventory Non-Mutation Guarantees

- Zero financial posting calls (`sync_gl_transaction`, `post_invoice`, `post_supplier_payment`, `approve_and_post_financials`, `post_return_note`) were added, triggered, or altered.
- Zero stock mutation calls (`sync_stock_ledger`, `accept_grn`, `ProductBatch` adjustments) were introduced or triggered.
- All endpoints added (`/api/inspect/...`, `/portal/api/inspect/...`) and hardened (`/api/transactions/.../source-explanation/`, `/api/v1/identity/relationships/`, `/api/v1/search/`) are decorated strictly `@require_GET` and perform read-only queries.
- Steps 1–10 accepted workflows and historical document numbers (`ORD-...`, `GRN-...`, `MATCH-...`) remain untouched.
