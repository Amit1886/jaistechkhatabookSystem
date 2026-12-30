# TASK 24873-R15 — Batch Traceability Acceptance

- **Known Gap**: `SalesReturn`, `PurchaseReturn`, and `StockLedger` have no `batch` FK in `0035_financial_document_models.py`.
- **Operational Impact**: Warehouse-level `StockLedger` traceability is active; batch-level return attribution is not enforced.
- **Assessment**: **ACCEPTED LIMITATION** for non-batch-regulated workflows; **BLOCKING GAP** only if pharma/food batch-recall compliance is required at go-live.
