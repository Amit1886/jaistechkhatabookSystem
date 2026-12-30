# TASK 24873-R7 — Model Architecture
- **Models**: `CreditNote`, `DebitNote`, `SalesReturn`, `PurchaseReturn` in `commerce/models.py`.
- **Common Fields**: `owner` (FK `AUTH_USER_MODEL`), `party` (FK `khataapp.Party`), `amount` (`DecimalField(12,2)`), `reason`, `status` (`draft`), `created_at`.
- **Specific Fields**: `CreditNote` (`invoice`, `number`, `tax_amount`); `DebitNote` (`order`, `number`, `tax_amount`); `SalesReturn` (`invoice`, `product`, `qty`); `PurchaseReturn` (`order`, `product`, `qty`).
- **Gap**: No `UniqueConstraint(owner, number)` on `CreditNote`/`DebitNote`, no `updated_at`/`posted_at`/`idempotency_key` yet.
