# TASK 24873-R11 — Sales Return Accounting Integration

- Posts balanced `LedgerTransaction` (`VoucherType.CREDIT_NOTE`, `reference_type="SalesReturn"`) on approval:
  - Debit `Sales Returns & Allowances` (`amount`)
  - Credit `Accounts Receivable` (`party=sales_return.party`, `amount`)
- Idempotent via `uniq_gl_txn_owner_source`.
- Cancellation of an approved return posts `SalesReturnReversal` (`VoucherType.JOURNAL`) without deleting `LedgerEntry` rows.
