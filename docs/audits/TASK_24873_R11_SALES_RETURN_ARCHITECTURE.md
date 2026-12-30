# TASK 24873-R11 — Sales Return Architecture

- Reuses `commerce.models.SalesReturn` from `0035_financial_document_models.py` (no schema changes).
- Service layer: `commerce/services/sales_returns.py` (`create_sales_return`, `submit_sales_return`, `approve_sales_return`, `post_sales_return_stock`, `post_sales_return_ledger`, `reject_sales_return`, `cancel_sales_return`).
- Strict `Decimal` arithmetic (`ROUND_HALF_UP`, 2 decimal places).
