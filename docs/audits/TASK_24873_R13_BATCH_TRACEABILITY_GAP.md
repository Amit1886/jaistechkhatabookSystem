# TASK 24873-R13 — Batch Traceability Gap Assessment

## 1. Schema Inspection (`0035_financial_document_models.py` & `ledger.models.StockLedger`)
- Neither `commerce.models.SalesReturn` nor `commerce.models.PurchaseReturn` has a `batch` ForeignKey.
- `ledger.models.StockLedger` tracks `(owner, product, warehouse, movement, quantity_in, quantity_out, reference_type, reference_id, reference_line_id)` without a `batch` ForeignKey.

## 2. Classification
- **Warehouse traceability**: **PASS**
- **Batch traceability**: **NOT IMPLEMENTED** (requires an explicit future migration adding `batch` FK to `SalesReturn`, `PurchaseReturn`, and/or `StockLedger`).
