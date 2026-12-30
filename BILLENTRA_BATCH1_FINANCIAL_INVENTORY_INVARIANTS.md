# BILLENTRA BATCH 1 — FINANCIAL & INVENTORY INVARIANTS

- **Primary DB (`db.sqlite3`):** `PRAGMA integrity_check = ok`, SHA-256 `4b70530163794f4b7afea195be3de1bd40691660e0fe68e77f473189f4f8dce3` (only `django_session` updated during earlier Playwright login test; zero financial/inventory mutations).
- **Ledger Balance:** `3397497.72 == 3397497.72` across `592` `LedgerTransaction` rows and `1240` `LedgerEntry` rows.
- **Historical Vouchers (805–811) & StockLedger (209–216):** Untouched.
