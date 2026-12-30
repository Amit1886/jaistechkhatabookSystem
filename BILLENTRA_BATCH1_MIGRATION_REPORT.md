# BILLENTRA BATCH 1 — MIGRATION & PREFLIGHT REPORT

- **Duplicate Preflight (`db.sqlite3`):**
  - `DUP_LEDGER_REF = []` (0 duplicate `(reference_type, reference_id)` in `ledger_ledgertransaction`)
  - `DUP_STOCK_REF = []` (0 duplicate `(reference_type, reference_id, product_id, warehouse_id)` in `ledger_stockledger`)
- **Schema Status:** Zero pending migrations (`makemigrations --check --dry-run` → `No changes detected`).
