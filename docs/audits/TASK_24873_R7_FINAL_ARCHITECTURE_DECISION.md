# TASK 24873-R7 — Final Architecture Decision
- `CreditNote`: **KEEP_AND_MIGRATE** (add `UniqueConstraint(owner, number)` + `idempotency_key` when implementing).
- `DebitNote`: **KEEP_AND_MIGRATE** (add `UniqueConstraint(owner, number)` + `idempotency_key` when implementing).
- `SalesReturn`: **KEEP_AND_MIGRATE** (link to `StockEntry` idempotency when implementing).
- `PurchaseReturn`: **KEEP_AND_MIGRATE** (link to `StockEntry` idempotency when implementing).
- **Recommended Order**: `0035` (`CreditNote`, `DebitNote`, `SalesReturn`, `PurchaseReturn`) → posting services (`LedgerEntry` + `StockEntry`) → list/create/detail/print views.
- **Status**: Audit **PASS**; awaiting explicit approval before generating `0035`.
