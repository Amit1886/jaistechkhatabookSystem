# TASK 24873-R12 — Purchase Return Accounting Integration

- Posts balanced `LedgerTransaction` (`VoucherType.DEBIT_NOTE`, `reference_type="PurchaseReturn"`) on approval:
  - Debit `Accounts Payable` (`party=purchase_return.party`, `amount`)
  - Credit `Purchase Returns & Allowances` (`amount`)
- Idempotent via `uniq_gl_txn_owner_source`.
- Cancellation of an approved return posts `PurchaseReturnReversal` (`VoucherType.JOURNAL`) without deleting `LedgerEntry` rows.
