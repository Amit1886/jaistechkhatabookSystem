# TASK 24873-R9 — Credit Note Inventory Separation

## 1. Financial-Only Policy
- `CreditNote` represents a financial adjustment only (rate difference, discount adjustment, billing correction).
- Approving, posting, or cancelling a `CreditNote` **never** modifies `Product.stock`, `Stock`, or `StockLedger`.
- Physical goods returns belong to `SalesReturn` (separate task).
