# TASK 24873-R10 — Debit Note Inventory Separation

## 1. Financial-Only Policy
- `DebitNote` represents a financial adjustment only (supplier overcharge, short supply claim, freight claim).
- Approving, posting, or cancelling a `DebitNote` **never** modifies `Product.stock`, `Stock`, or `StockLedger`.
- Physical goods returns belong to `PurchaseReturn` / `SalesReturn` (separate tasks).
