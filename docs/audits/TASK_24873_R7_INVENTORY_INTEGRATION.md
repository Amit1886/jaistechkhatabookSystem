# TASK 24873-R7 — Inventory Integration
- **Authoritative Stock**: `Stock`, `StockEntry`, `StockLedger` (`commerce/models.py`).
- **SalesReturn**: Restores saleable stock (`IN`) only after validation (`returned_qty <= sold_qty`).
- **PurchaseReturn**: Deducts stock (`OUT`) with `returned_qty <= received_qty` and atomic idempotency.
