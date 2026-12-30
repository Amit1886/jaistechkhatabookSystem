# TASK 24873-R5 — Migration Discrepancy Audit
- **Before (`task-30398`)**: 20+ field/constraint discrepancies across `Order`, `OrderItem`, `Quotation`, `Stock`, `StockEntry`, `TransportReceipt`, `SalesVoucher`.
- **After (`task-30432`)**: `OrderItem`, `Quotation`, `Stock`, `StockEntry`, `TransportReceipt` discrepancies all resolved; remaining: `Order.uniq_commerce_order_source_quotation` + un-migrated `CreditNote`/`DebitNote`/`SalesReturn`/`PurchaseReturn`.
