# TASK 24873-R11 — Sales Return Inventory Integration

- Integrates with `ledger.models.StockLedger` (never mutates `Product.stock` directly).
- `saleable` condition posts `StockLedger` `IN` with `warehouse` and `reference_type="SalesReturn"`, idempotent via `uniq_stock_ledger_ref_line_product`.
- `damaged` condition does NOT restock into available saleable `StockLedger`.
- Cancellation of an approved saleable return posts `StockLedger` `OUT` (`reference_type="SalesReturnReversal"`).
- Note: `SalesReturn` model in `0035` does not have a `batch` FK; warehouse-level `StockLedger` traceability is implemented.
