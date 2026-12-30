# TASK 24873-R13 — Inventory Reconciliation Audit

## 1. Authoritative Stock Ledger (`ledger.models.StockLedger`)
- **R9 Credit Note & R10 Debit Note**: Financial-only adjustments; zero `StockLedger` rows created and zero `Product.stock` mutations.
- **R11 Sales Return**: `saleable` approval posts `StockLedger` `IN` (`reference_type="SalesReturn"`, `warehouse`); `damaged` approval posts no saleable stock. Cancellation posts `StockLedger` `OUT` (`SalesReturnReversal`).
- **R12 Purchase Return**: Approval/dispatch posts `StockLedger` `OUT` (`reference_type="PurchaseReturn"`, `warehouse`). Cancellation posts `StockLedger` `IN` (`PurchaseReturnReversal`).
- Status: **PASS**.
