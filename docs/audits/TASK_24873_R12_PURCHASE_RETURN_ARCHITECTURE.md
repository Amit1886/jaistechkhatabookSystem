# TASK 24873-R12 — Purchase Return Architecture

- Reuses `commerce.models.PurchaseReturn` from `0035_financial_document_models.py` (no schema changes).
- Service layer: `commerce/services/purchase_returns.py`.
- Strict `Decimal` arithmetic (`ROUND_HALF_UP`, 2 decimal places).
