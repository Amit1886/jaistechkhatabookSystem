# TASK 24873-R14 — Batch Traceability Architecture Proposal

## 1. Current State
- `SalesReturn`, `PurchaseReturn`, and `StockLedger` do not currently have a `batch` ForeignKey (`NOT IMPLEMENTED`).

## 2. Proposed Minimum Schema Changes (Future Migration)
- Add nullable `batch = ForeignKey("procurement.ProductBatch", null=True, blank=True, on_delete=PROTECT)` to:
  - `commerce.SalesReturn`
  - `commerce.PurchaseReturn`
  - `ledger.StockLedger`
- Historical records: leave `batch=NULL` where source batch evidence is absent; enforce `batch` selection only for batch-tracked products going forward.
- Rollback: reverse migration drops the nullable `batch_id` column.
