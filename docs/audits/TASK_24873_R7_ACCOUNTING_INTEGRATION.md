# TASK 24873-R7 — Accounting Integration
- **Authoritative Ledger**: `ledger.models.LedgerEntry`.
- **CreditNote**: Dr Sales/Revenue + Tax, Cr Party Receivable.
- **DebitNote**: Dr/Cr depending on supplier vs customer context.
- **SalesReturn / PurchaseReturn**: Atomic `transaction.atomic()` posting with idempotency key to prevent duplicate `LedgerEntry` rows.
