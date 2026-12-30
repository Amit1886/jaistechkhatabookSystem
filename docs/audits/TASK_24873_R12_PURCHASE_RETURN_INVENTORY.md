# TASK 24873-R12 — Purchase Return Inventory Integration

- Integrates with `ledger.models.StockLedger` (never mutates `Product.stock` directly).
- Approval posts `StockLedger` `OUT` with `warehouse` and `reference_type="PurchaseReturn"`, idempotent via `uniq_stock_ledger_ref_line_product`.
- Cancellation of an approved return posts `StockLedger` `IN` (`reference_type="PurchaseReturnReversal"`).
- Batch traceability: **NOT IMPLEMENTED** (`PurchaseReturn` model in `0035` has no `batch` FK; warehouse-level `StockLedger` traceability is implemented).
